#!/usr/bin/env python3
"""Receive ROS 2 camera frames and save YOLO-annotated JPEGs."""

from pathlib import Path

import cv2
import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import CompressedImage


class YoloSubscriber(Node):
    def __init__(self):
        super().__init__("yolo_image_subscriber")
        topic = self.declare_parameter("topic", "/camera/image_raw/compressed").value
        weights = self.declare_parameter("weights", "").value
        default_dir = "annotated_frames" if weights else "received_frames"
        output_dir = self.declare_parameter("output_dir", default_dir).value
        self.image_size = self.declare_parameter("image_size", 320).value
        self.confidence = self.declare_parameter("confidence", 0.25).value
        if self.image_size <= 0:
            raise ValueError("image_size must be a positive integer")
        if not 0 <= self.confidence <= 1:
            raise ValueError("confidence must be between 0 and 1")

        self.model = None
        if weights:
            weights_path = Path(weights).expanduser()
            if not weights_path.is_file():
                raise FileNotFoundError(f"YOLO weights file does not exist: {weights_path}")
            from ultralytics import YOLO

            self.model = YOLO(str(weights_path), task="detect")

        self.output_dir = Path(output_dir).expanduser()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.subscription = self.create_subscription(
            CompressedImage, topic, self.receive_frame, qos
        )
        mode = "YOLO inference" if self.model is not None else "receive-only"
        self.get_logger().info(f"Listening on {topic} in {mode} mode. Saving to {self.output_dir}")

    def receive_frame(self, message):
        stamp = message.header.stamp
        filename = f"frame_{stamp.sec}_{stamp.nanosec:09d}.jpg"
        destination = self.output_dir / filename
        image_bytes = bytes(message.data)
        if not image_bytes:
            self.get_logger().warning(f"Received an empty JPEG for {filename}")
            return

        try:
            if self.model is None:
                destination.write_bytes(image_bytes)
                return

            frame = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                self.get_logger().warning(f"Could not decode {filename}")
                return
            result = self.model.predict(
                source=frame,
                imgsz=self.image_size,
                conf=self.confidence,
                device="cpu",
                verbose=False,
            )[0]
            if not cv2.imwrite(str(destination), result.plot()):
                raise OSError("JPEG write failed")
        except (OSError, cv2.error) as error:
            self.get_logger().error(f"Could not process {filename}: {error}")


def main():
    rclpy.init()
    node = None
    try:
        node = YoloSubscriber()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
