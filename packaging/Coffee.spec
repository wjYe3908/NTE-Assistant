from pathlib import Path
from importlib.util import find_spec
from importlib.metadata import distribution
import sys
root=Path(SPECPATH).parent
src=root/'src'
import subprocess
subprocess.run([sys.executable,str(src/'guide_build.py')],check=True)
viewer=root/'build'/'viewer'/'GuideViewer.exe'
ocr=Path(find_spec('rapidocr_onnxruntime').origin).parent
model=ocr/'models'/'ch_PP-OCRv3_rec_infer.onnx'
detector=ocr/'models'/'ch_PP-OCRv3_det_infer.onnx'
licenses=[(str(Path(sys.base_prefix)/'LICENSE.txt'),'notices/python')]
for name in ['numpy','onnxruntime','opencv-python','pywin32','mss','pillow','pyyaml','rapidocr-onnxruntime']:
    pkg=distribution(name)
    for file in pkg.files or []:
        if file.name.lower().startswith(('license','thirdpartynotices')) and pkg.locate_file(file).is_file():
            licenses.append((str(pkg.locate_file(file)),str(Path('notices')/name/file.parent)))
a=Analysis([str(src/'main.py')],pathex=[str(src)],binaries=[],
    datas=licenses+[(str(detector),'rapidocr_onnxruntime/models'),(str(root/"docs"/"daily.md"),"."),(str(viewer),"."),(str(src/'assets'),'assets'),(str(model),'rapidocr_onnxruntime/models')],
    hiddenimports=['win32timezone','numpy._core._exceptions'],hookspath=[],runtime_hooks=[],
    excludes=['torch','paddle','tensorflow','scipy','matplotlib','pandas','IPython','pytest',
    'sklearn','torchvision','transformers','onnx','sympy','notebook','jupyter','PyQt5','PyQt6',
    'PySide6','setuptools','numba','cryptography','sphinx','boto3','nltk','h5py','wx','psutil'])
a.binaries=[item for item in a.binaries if not Path(item[0]).name.lower().startswith(('opencv_videoio_ffmpeg','onnxruntime.dll','libscipy_openblas64_-43e11ff0749b8cbe0a615c9cf6737e0e.dll'))]
a.datas=[item for item in a.datas if not item[0].endswith('.onnx') or item[0].endswith((model.name,detector.name))]
assert all(any(item[0].endswith(m.name) for item in a.datas) for m in (model,detector))
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name='Coffee',debug=False,strip=False,upx=False,
        console=False,icon=str(src/'assets'/'coffee.ico'))
coll=COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='Coffee')

