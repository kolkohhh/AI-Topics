# Crazy Taxi camera and YOLO on the Raspberry Pi

These two scripts target Ubuntu 22.04 and ROS 2 Humble on a Raspberry Pi with a USB camera. Run both nodes on the Pi. The laptop provides SSH access and a way to view saved results.

The model learns the appearance of humans, buses, and semis from its training images. The trained best.pt checkpoint supplies that learned information and its class names. Gameplay training supports detection of similar gameplay images. Camera images of real people and vehicles can have substantially different results. Test the environment required for the demonstration. A camera pointed at gameplay on a screen also introduces reflections, screen borders, and perspective changes.

1. Obtain the best.pt checkpoint from the collaborator's early-stopped training run. The supplied project README reports the best epoch as 33. The code archive contains the scripts and this guide. It needs the checkpoint separately. Use held-out test images from within the first 40 minutes to measure performance, as required by the assignment. Confirm with your collaborator that those test images were excluded from model training and selection.

2. On the Pi, identify the address and architecture.

   ```bash
   hostname -I
   dpkg --print-architecture
   ls /dev/video*
   ```

   The Python dependency instructions below assume arm64. If the architecture is armhf, check availability of compatible PyTorch packages before continuing the inference installation.

3. Download crazy_taxi_pi.zip and place it next to best.pt on your laptop. From a laptop terminal in that folder, run the following commands. Replace YOUR_PI_USER and PI_IP throughout this guide with your actual Pi username and address.

   ```bash
   ssh YOUR_PI_USER@PI_IP "mkdir -p ~/crazy_taxi"
   scp crazy_taxi_pi.zip best.pt YOUR_PI_USER@PI_IP:~/crazy_taxi/
   ssh YOUR_PI_USER@PI_IP
   ```

   If SSH times out on school Wi-Fi, ask IT or the instructor which network permits laptop-to-Pi connections. You can also run directly on the Pi using a monitor and keyboard.

4. In the SSH terminal, install prerequisites and extract the code.

   ```bash
   sudo apt update
   sudo apt install -y unzip python3-venv python3-opencv python3-numpy ros-humble-rclpy ros-humble-sensor-msgs v4l-utils
   cd ~/crazy_taxi
   unzip -n crazy_taxi_pi.zip
   source /opt/ros/humble/setup.bash
   /usr/bin/python3 -m venv --system-site-packages .venv
   source .venv/bin/activate
   python3 -m pip install 'numpy<2' 'opencv-python<4.12' ultralytics
   python3 -c "import rclpy, cv2, numpy, ultralytics; from sensor_msgs.msg import CompressedImage; print('Imports OK')"
   ```

   Use the Ultralytics version from the training machine if checkpoint loading reports a version mismatch. The NumPy and OpenCV limits above keep the environment compatible with NumPy 1.x. The system Python and system-site-packages option make the installed ROS 2 Python modules available inside the virtual environment.

5. Verify the model and its class mapping.

   ```bash
   cd ~/crazy_taxi
   source /opt/ros/humble/setup.bash
   source .venv/bin/activate
   python3 -c "from ultralytics import YOLO; model = YOLO('best.pt'); print(model.names)"
   ```

   Expect IDs 0, 1, and 2 to correspond to human, bus, and semi. A different mapping means you should confirm the checkpoint with your collaborator before continuing.

6. Test capture first. In terminal A, with the ROS environment and virtual environment sourced, start the publisher.

   ```bash
   cd ~/crazy_taxi
   python3 camera_publisher.py
   ```

   It defaults to /dev/video0 and one saved JPEG per second in camera_frames/. It publishes the same JPEG bytes on /camera/image_raw/compressed. If the camera cannot open, inspect the available devices with v4l2-ctl --list-devices. Try the listed capture device using the device parameter.

   ```bash
   python3 camera_publisher.py --ros-args -p device:=/dev/video2
   ```

   If access is denied, check ls -l /dev/video0 and groups. A user missing the camera's video group can run sudo usermod -aG video "$USER" and log out completely before reconnecting.

7. Open terminal B on your laptop and SSH into the Pi again. Prepare the environment and verify ROS reception without inference.

   ```bash
   cd ~/crazy_taxi
   source /opt/ros/humble/setup.bash
   source .venv/bin/activate
   python3 yolo_subscriber.py
   ```

   Keep terminal A running. Received files should appear in received_frames/ with names matching files in camera_frames/. In a third SSH terminal, source ROS 2 and inspect communication.

   ```bash
   source /opt/ros/humble/setup.bash
   ros2 node list
   ros2 topic info /camera/image_raw/compressed --verbose
   ls ~/crazy_taxi/camera_frames | tail -5
   ls ~/crazy_taxi/received_frames | tail -5
   ```

   Expect nodes /usb_camera_publisher and /yolo_image_subscriber, with a publisher and subscriber on the compressed image topic. Each received JPEG should be identical to its matching camera JPEG. Both nodes use best-effort reliability and a queue depth of one.

8. Press Ctrl+C in terminal B to stop the receive-only subscriber. Start inference in that same terminal.

   ```bash
   python3 yolo_subscriber.py --ros-args -p weights:=./best.pt
   ```

   Inference uses the Pi CPU and saves output in annotated_frames/. Images without detections are also saved. Open them and inspect the boxes, labels, and confidence scores to verify detections. Inference may process fewer frames per second than capture. The subscriber retains one queued message.

9. To test the model independently of ROS 2, copy a held-out image to ~/crazy_taxi/test.jpg and run the command below in an activated environment. It prints detections and saves an annotated image under model_test/predict/. Inspect that output against the known objects in the image.

   ```bash
   yolo predict model=best.pt source=test.jpg device=cpu imgsz=320 conf=0.25 save=True project=model_test
   ```

   For a labeled held-out test set, use yolo val with its data.yaml and split=test after configuring a test entry in that YAML. The project's current YAML has train and val entries. Checking live output and measuring accuracy on labeled held-out data provide different evidence of success.

10. From a terminal on your laptop, retrieve results for viewing and your demonstration.

    ```bash
    scp -r YOUR_PI_USER@PI_IP:~/crazy_taxi/annotated_frames ./pi_demo_results
    ```

    Use Ctrl+C to stop each node when finished, since the publisher continues saving images while running. Capture a demonstration video showing the USB camera setup, both ROS 2 nodes, and annotated results. Commit the scripts and your measured results to your project repository for the contribution history required by the assignment.

Both scripts accept topic and output_dir ROS parameters. The publisher accepts capture_hz as a decimal value, for example --ros-args -p capture_hz:=2.0. The subscriber accepts image_size and confidence and defaults to 320 and 0.25. Increasing image_size to 640 can help test small objects but increases inference work on the Pi. For example, use --ros-args -p weights:=./best.pt -p image_size:=640.

The cloud checks exercised JPEG saving and callback behavior with simulated ROS 2, camera, and model objects. USB camera operation, live ROS 2 transport, and trained-model inference require verification on the Pi.
