"""Files of the recognition models. Run alone to download them: python models.py <directory>."""

import hashlib
import shutil
import sys
import urllib.request
from pathlib import Path

CORAL = "https://raw.githubusercontent.com/google-coral/test_data/master/"
BIRDER = "https://github.com/Jellman86/YetAnother-WhosAtMyFeeder/releases/download/models/"
MODEL_FILE = "mobilenet_v2_1.0_224_inat_bird_quant.tflite"
LABELS_FILE = "inat_bird_labels.txt"
EUROPE_FILE = "convnext_v1_tiny_eu_common.onnx"
EXPERT_FILE = "rope_vit_b14_eu_common_336.onnx"
YOLOX = "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/"
LOCATOR_FILE = "yolox_tiny.onnx"
SHA256 = {
    CORAL + MODEL_FILE: "350fcd8cf1df1560060d464595dfed8b174b05792788052896004848d9ad04f9",
    CORAL + LABELS_FILE: "a16108dfe3f8daff015b87a97ab6a17e717b9b1bccd719f6d8f747746d7b9277",
    BIRDER + EUROPE_FILE: "a638ea3457e0c50bd8259869aa72351f576eb13c2f353fd36b56b78013e77f7f",
    BIRDER + EXPERT_FILE: "867e373f488379a57d12aa872ef7fbe9b48a318b3a18fefeb16f891332cda461",
    YOLOX + LOCATOR_FILE: "427cc366d34e27ff7a03e2899b5e3671425c262ea2291f88bb942bc1cc70b0f7",
}


def download_models(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for url, expected in SHA256.items():
        target = directory / url.rsplit("/", 1)[1]
        if target.exists():
            continue
        partial = target.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=60) as response, partial.open("wb") as file:
            shutil.copyfileobj(response, file)
        with partial.open("rb") as file:
            found = hashlib.file_digest(file, "sha256").hexdigest()
        if found != expected:
            partial.unlink()
            raise ValueError(f"unexpected content for {target.name}")
        partial.rename(target)


if __name__ == "__main__":
    download_models(Path(sys.argv[1]))
