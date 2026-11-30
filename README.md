# AI-Topics

Raspberry Pi camera capture and ROS 2 YOLO inference for the Crazy Taxi class project.

The target setup is a Raspberry Pi 4 running Ubuntu 22.04.5 and ROS 2 Humble, with a USB camera. The class IDs are 0 for human, 1 for bus, and 2 for semi.

## Camera and inference

- `ros2_yolo/camera_publisher.py` captures USB camera frames, saves JPEGs, and publishes them on `/camera/image_raw/compressed`.
- `ros2_yolo/yolo_subscriber.py` receives those images, optionally runs trained Ultralytics YOLO weights on the CPU, and saves annotated JPEGs.
- [The Pi setup guide](ros2_yolo/README.md) covers SSH transfer, installation, camera checks, ROS 2 checks, and inference testing.

Both scripts run directly with Python after sourcing the ROS 2 environment. The publisher defaults to one image per second. The subscriber defaults to receive-only mode until a weights path is supplied.

## Use the collaborator's model

The dataset and training project is maintained by [Ali Hassan](https://github.com/4lifhassan-ux/crazy-taxi-yolo-project). Its supplied README reports 1,610 labeled images, an 80/20 training and validation split, and YOLOv8n training. It reports the best epoch as 33 in the run that stopped at epoch 48. These figures come from the collaborator's README. The training files and results have yet to be inspected directly in this workspace.

The trained `best.pt` checkpoint supplies the learned model and class names used by the subscriber. Copy that checkpoint into `~/crazy_taxi/` on the Pi, then run the following commands from the scripts directory with the camera publisher running in another terminal.

```bash
source /opt/ros/humble/setup.bash
source .venv/bin/activate
python3 yolo_subscriber.py --ros-args -p weights:=./best.pt
```

To locate the checkpoint, clone the collaborator's repository on a computer with access and search it.

```bash
git clone https://github.com/4lifhassan-ux/crazy-taxi-yolo-project.git
find crazy-taxi-yolo-project -type f -name best.pt
```

Confirm the result belongs to the best early-stopped training run. The exact checkpoint location has yet to be verified. If no checkpoint appears, ask the collaborator to share the trained `best.pt` or its download location. Git LFS pointer files need their actual binary contents downloaded with Git LFS before use.

Copy the checkpoint from that computer to the Pi. Replace `PATH_TO_BEST_PT`, `YOUR_PI_USER`, and `PI_IP` with the actual values. The setup guide creates the destination directory.

```bash
scp PATH_TO_BEST_PT YOUR_PI_USER@PI_IP:~/crazy_taxi/best.pt
```

The dataset YAML is used for training and labeled evaluation. Its supplied `path: /workspaces/ml_2026/src/dataset` belongs to the training machine. Update that path in your local copy if you move the dataset for evaluation. Live inference loads the checkpoint directly.

Gameplay-trained detection should be tested on the actual demonstration scene. Camera views of real people and vehicles can differ substantially from the training footage.

## Dataset preparation

`step3/prepare_dataset.py` uses FFmpeg to extract 2,400 uniquely numbered JPEGs at one frame per second, and can split reviewed YOLO labels and images into training and validation folders. `step3/data.yaml` provides the three-class mapping.

```bash
python3 step3/prepare_dataset.py extract source_video.mp4 frames
python3 step3/prepare_dataset.py split frames reviewed_labels dataset
```

The split defaults to 80/20 in chronological order. Each input image needs a reviewed label file. An empty label file represents a reviewed image with no target objects. The helper checks class IDs and normalized bounding-box coordinates. The final project also requires a held-out test set, which must be prepared separately. All footage used for training or testing must come from the first 40 minutes, according to the project instructions.

## Verification and demonstration

Cloud checks covered extraction and splitting on generated video, Python syntax, and camera/subscriber callbacks with simulated hardware, ROS 2, and model objects. USB camera capture, live ROS 2 communication, trained-checkpoint compatibility, and inference speed need verification on the Pi. Follow the staged checks in the Pi setup guide and record the observed results for the final presentation.

The project requires a demonstration video and presentation, plus GitHub commit history and a README documenting results. Keep the model weights, datasets, and generated captures in local storage or their existing shared location.
