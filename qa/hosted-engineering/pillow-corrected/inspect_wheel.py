"""Generated-image and PE inventory; private only."""
import ctypes
import hashlib
import io
import json
import pathlib
import sys
import zipfile
import pefile
from PIL import Image, ImageDraw, ImageFont, features
def need(x,m):
    if not x:
        raise RuntimeError(m)
def emit(k,v):
    print("PILLOW_"+k,json.dumps(v,sort_keys=True),flush=True)
out=pathlib.Path(sys.argv[1])
wheel=pathlib.Path(sys.argv[2])
required=["jpg","zlib","freetype2","libtiff","littlecms2","webp","jpg_2000","avif","raqm","fribidi","harfbuzz"]
need(all(features.check(x) for x in required) and not features.check("libimagequant"),"REQUIRED_FEATURES")
need(features.version("freetype2")=="2.15.0","FREETYPE_VERSION")
pixels=bytes((i*17+31)%256 for i in range(32*32*3))
image=Image.frombytes("RGB",(32,32),pixels)
stream=io.BytesIO()
image.save(stream,format="JPEG2000",irreversible=False)
stream.seek(0)
with Image.open(stream) as decoded:
    need(decoded.format=="JPEG2000" and decoded.mode=="RGB" and decoded.size==(32,32) and decoded.tobytes()==pixels,"JPEG2000_ROUNDTRIP")
canvas=Image.new("RGB",(120,32))
font=ImageFont.load_default(size=16).font_variant(layout_engine=ImageFont.Layout.RAQM)
need(font.layout_engine==ImageFont.Layout.RAQM,"RAQM_LAYOUT_ENGINE")
ImageDraw.Draw(canvas).text((2,2),"PilotODIN",font=font,direction="ltr",fill="white")
need(canvas.getbbox() is not None,"RAQM_DRAW")
root=pathlib.Path(sys.prefix).resolve()
libs=[p for p in root.rglob("*.dll") if p.is_file()]
k=ctypes.WinDLL("kernel32",use_last_error=True)
k.GetModuleHandleW.argtypes=[ctypes.c_wchar_p]
k.GetModuleHandleW.restype=ctypes.c_void_p
installed={}
for name in ("openjp2","brotlidec","brotlicommon","fribidi"):
    matched=[p for p in libs if name in p.name.lower()]
    need(len(matched)==1 and k.GetModuleHandleW(str(matched[0].resolve())), "EXPECTED_MODULE_"+name)
    installed[name]={"name":matched[0].name,"sha256":hashlib.sha256(matched[0].read_bytes()).hexdigest()}
decoder=ctypes.CDLL(str(next(p for p in libs if "brotlidec" in p.name.lower())))
decoder.BrotliDecoderVersion.restype=ctypes.c_uint32
need(decoder.BrotliDecoderVersion()==((1<<24)|(2<<12)|1),"BROTLI_VERSION")
inventory={}
with zipfile.ZipFile(wheel) as z:
    for n in z.namelist():
        if not n.lower().endswith((".dll",".pyd")):
            continue
        data=z.read(n)
        pe=pefile.PE(data=data,fast_load=True)
        try:
            need(pe.FILE_HEADER.Machine==0x8664,"PE_MACHINE")
            pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"]])
            imports=sorted({e.dll.decode("ascii") for attr in ("DIRECTORY_ENTRY_IMPORT","DIRECTORY_ENTRY_DELAY_IMPORT") for e in getattr(pe,attr,[])})
            inventory[n]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"imports":imports}
        finally:
            pe.close()
for item in installed.values():
    need(any(pathlib.PurePosixPath(n).name==item["name"] and d["sha256"]==item["sha256"] for n,d in inventory.items()),"LOADED_WHEEL_IDENTITY")
raw=out/"installed"/"pilotodin-x64-windows"/"bin"
native={p.name:{"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(raw.glob("*.dll"))}
need(all(any(n in q.lower() for q in native) for n in ("openjp2","brotlidec","brotlicommon","fribidi")),"RAW_NATIVE_INVENTORY")
emit("PE_INVENTORY",inventory)
emit("RAW_NATIVE_INVENTORY",native)
emit("FEATURES",{"required":{n:features.version(n) for n in required},"jpeg2000_roundtrip":"PASS","raqm_draw":"PASS","imagequant":False,
                 "loaded":installed,"repair_mapping":"Raw/repaired names and measured digests; no byte-equality claim"})
print("PILLOW_INSPECTION_PASS",flush=True)
