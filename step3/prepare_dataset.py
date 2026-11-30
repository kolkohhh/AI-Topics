#!/usr/bin/env python3
"""Extract one JPEG per second and assemble a reviewed YOLO dataset."""

import argparse
import math
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


def extract(video: Path, frames: Path, seconds: int) -> None:
    if frames.exists():
        raise ValueError(f"Frame output already exists: {frames}")

    frames.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=frames.parent) as staging:
        extracted = Path(staging) / "frames"
        extracted.mkdir()
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
                "-i", str(video.resolve()), "-map", "0:v:0", "-an",
                "-vf", "setpts=PTS-STARTPTS,fps=1:start_time=0",
                "-frames:v", str(seconds), "-q:v", "2", "-start_number", "0",
                str(extracted / "frame_%06d.jpg"),
            ],
            check=True,
        )
        count = len(list(extracted.glob("*.jpg")))
        if count != seconds:
            raise ValueError(
                f"Expected {seconds} frames, got {count}. Check the video duration."
            )
        extracted.rename(frames)
    print(f"Extracted {seconds} numbered JPEGs to {frames}")


def validate_label(label: Path) -> set[int]:
    classes = set()
    for line_number, line in enumerate(label.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            class_id, *coordinates = line.split()
            x, y, width, height = map(float, coordinates)
            if class_id not in {"0", "1", "2"}:
                raise ValueError
            if not all(math.isfinite(value) and 0 <= value <= 1
                       for value in (x, y, width, height)):
                raise ValueError
            # Allow for decimal rounding in annotation exports.
            if width == 0 or height == 0 or any(
                center - extent / 2 < -1e-6 or center + extent / 2 > 1 + 1e-6
                for center, extent in ((x, width), (y, height))
            ):
                raise ValueError
        except ValueError:
            raise ValueError(f"Invalid YOLO box in {label}, line {line_number}") from None
        classes.add(int(class_id))
    return classes


def split(frames: Path, labels: Path, dataset: Path, val_fraction: float) -> None:
    if dataset.exists():
        raise ValueError(f"Dataset output already exists: {dataset}")
    if not 0 < val_fraction < 1:
        raise ValueError("Validation fraction must be between 0 and 1.")

    images = sorted(frames.glob("frame_*.jpg"))
    if len(images) < 2:
        raise ValueError("Need at least two frames to create both splits.")

    missing = [image.stem for image in images if not (labels / f"{image.stem}.txt").is_file()]
    if missing:
        raise ValueError(
            f"{len(missing)} frames lack reviewed label files. First missing: {missing[0]}. "
            "Use an empty .txt only for a reviewed frame that contains no target objects."
        )

    classes_by_frame = {}
    for image in images:
        classes_by_frame[image.stem] = validate_label(labels / f"{image.stem}.txt")

    validation_count = max(1, min(len(images) - 1, round(len(images) * val_fraction)))
    partitions = {"train": images[:-validation_count], "val": images[-validation_count:]}
    dataset.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dataset.parent) as staging:
        output = Path(staging) / "dataset"
        for partition, items in partitions.items():
            image_dir = output / "images" / partition
            label_dir = output / "labels" / partition
            image_dir.mkdir(parents=True)
            label_dir.mkdir(parents=True)
            for image in items:
                shutil.copyfile(image, image_dir / image.name)
                label_name = f"{image.stem}.txt"
                shutil.copyfile(labels / label_name, label_dir / label_name)
        shutil.copyfile(Path(__file__).with_name("data.yaml"), output / "data.yaml")
        output.rename(dataset)

    names = ("human", "bus", "semi")
    for partition, items in partitions.items():
        present = set().union(*(classes_by_frame[image.stem] for image in items))
        print(f"{partition}: {len(items)} images and {len(items)} labels")
        absent = [name for class_id, name in enumerate(names) if class_id not in present]
        if absent:
            print(f"  Classes absent from {partition}: {', '.join(absent)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    extraction = commands.add_parser("extract")
    extraction.add_argument("video", type=Path)
    extraction.add_argument("frames", type=Path)
    extraction.add_argument("--seconds", type=int, default=2400)

    splitting = commands.add_parser("split")
    splitting.add_argument("frames", type=Path)
    splitting.add_argument("labels", type=Path)
    splitting.add_argument("dataset", type=Path)
    splitting.add_argument("--val-fraction", type=float, default=0.2)

    args = parser.parse_args()
    try:
        if args.command == "extract":
            if args.seconds < 1:
                raise ValueError("Duration must be at least one second.")
            extract(args.video, args.frames, args.seconds)
        else:
            split(args.frames, args.labels, args.dataset, args.val_fraction)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
