#!/usr/bin/env python3
"""Save USB camera frames as JPEGs and publish them over ROS 2."""

import math
from array import array
from pathlib import Path

import cv2
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import CompressedImage


class CameraPublisher(Node):
    def __init__(self):
        super().__init__("usb_camera_publisher")
        device = self.declare_parameter("device", "/dev/video0").value
        topic = self.declare_parameter("topic", "/camera/image_raw/compressed").value
        output_dir = self.declare_parameter("output_dir", "camera_frames").value
        capture_hz = self.declare_parameter("capture_hz", 1.0).value
        if not math.isfinite(capture_hz) or capture_hz <= 0:
            raise ValueError("capture_hz must be a positive number")

        self.output_dir = Path(output_dir).expanduser()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.publisher = self.create_publisher(CompressedImage, topic, qos)
        self.timer = self.create_timer(1.0 / capture_hz, self.capture_frame)

        self.camera = cv2.VideoCapture(device, cv2.CAP_V4L2)
        if not self.camera.isOpened():
            self.camera.release()
            raise RuntimeError(f"Cannot open USB camera at {device}")
        self.camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self.get_logger().info(f"Saving to {self.output_dir} and publishing on {topic}")

    def capture_frame(self):
        captured, frame = self.camera.read()
        if not captured:
            self.get_logger().warning("USB camera did not return a frame")
            return

        stamp = self.get_clock().now().to_msg()
        filename = f"frame_{stamp.sec}_{stamp.nanosec:09d}.jpg"
        try:
            encoded, jpeg = cv2.imencode(".jpg", frame)
            if not encoded:
                raise OSError("JPEG encoding failed")
            image_bytes = jpeg.tobytes()
            (self.output_dir / filename).write_bytes(image_bytes)
        except (OSError, cv2.error) as error:
            self.get_logger().error(f"Could not save {filename}: {error}")
            return

        message = CompressedImage()
        message.header.stamp = stamp
        message.header.frame_id = "usb_camera_optical_frame"
        message.format = "bgr8; jpeg compressed bgr8"
        message.data = array("B", image_bytes)
        self.publisher.publish(message)

    def destroy_node(self):
        self.camera.release()
        return super().destroy_node()


def main():
    rclpy.init()
    node = None
    try:
        node = CameraPublisher()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
