"""Alinhamento de perfis de terreno por CUDA, usando NVRTC incluído no acervo."""
import ctypes as ct
import os
import numpy as np
from common import ROOT, dump, file_sha, read, sha, write

ptr=ct.c_void_p
integer=ct.c_int
uint=ct.c_uint
size=ct.c_size_t
device_pointer=ct.c_uint64


def api(lib,name,args):
    fn=getattr(lib,name);fn.argtypes=args;fn.restype=integer
    def checked(*values):
        code=fn(*values)
        if code:raise RuntimeError(f"{name} retornou {code}")
    return checked


def compile_kernel():
    lock=read(ROOT/"config/gpu.lock.json")
    for item in lock:
        if file_sha(ROOT/item["path"])!=item["sha256"]:raise ValueError(item["path"])
    source=(ROOT/"tools/terrain.cu").read_bytes()
    key=sha(source+"".join(f["sha256"] for f in lock).encode())
    path=ROOT/"cache/cuda"/(key+".ptx")
    if path.is_file():return path.read_bytes()
    directory=ROOT/"vendor/nvrtc"
    with os.add_dll_directory(str(directory)):
        nv=ct.WinDLL(str(directory/"nvrtc64_120_0.dll"))
        program=ptr()
        api(nv,"nvrtcCreateProgram",[ct.POINTER(ptr),ct.c_char_p,ct.c_char_p,integer,ptr,ptr])(ct.byref(program),source,b"terrain.cu",0,None,None)
        try:
            opts=(ct.c_char_p*1)(b"--gpu-architecture=compute_75")
            try:api(nv,"nvrtcCompileProgram",[ptr,integer,ct.POINTER(ct.c_char_p)])(program,1,opts)
            except RuntimeError as ex:
                count=size();api(nv,"nvrtcGetProgramLogSize",[ptr,ct.POINTER(size)])(program,ct.byref(count))
                buff=ct.create_string_buffer(count.value);api(nv,"nvrtcGetProgramLog",[ptr,ptr])(program,buff)
                raise RuntimeError(buff.value.decode(errors="replace")) from ex
            count=size();api(nv,"nvrtcGetPTXSize",[ptr,ct.POINTER(size)])(program,ct.byref(count))
            ptx=ct.create_string_buffer(count.value);api(nv,"nvrtcGetPTX",[ptr,ptr])(program,ptx)
            write(path,ptx.value);return ptx.value
        finally:
            api(nv,"nvrtcDestroyProgram",[ct.POINTER(ptr)])(ct.byref(program))


def evaluate(pairs):
    drv=ct.WinDLL("nvcuda.dll",winmode=0x800)
    api(drv,"cuInit",[uint])(0)
    dev=integer();api(drv,"cuDeviceGet",[ct.POINTER(integer),integer])(ct.byref(dev),0)
    name=ct.create_string_buffer(128);api(drv,"cuDeviceGetName",[ptr,integer,integer])(name,len(name),dev)
    ptx=compile_kernel();binary=ct.create_string_buffer(ptx)
    ctx=ptr();api(drv,"cuDevicePrimaryCtxRetain",[ct.POINTER(ptr),integer])(ct.byref(ctx),dev)
    module=ptr();allocations=[]
    try:
        api(drv,"cuCtxSetCurrent",[ptr])(ctx)
        api(drv,"cuModuleLoadData",[ct.POINTER(ptr),ptr])(ct.byref(module),binary)
        kernel=ptr();api(drv,"cuModuleGetFunction",[ct.POINTER(ptr),ptr,ct.c_char_p])(ct.byref(kernel),module,b"terreno")
        # Os perfis são proporções de seis células por faixa. Recuperar essas contagens
        # mantém o resultado independente de operações em ponto flutuante da GPU.
        arrays=[np.ascontiguousarray(np.rint(np.stack([p[side] for p in pairs])*6),dtype=np.uint8) for side in (0,1)]
        result=np.empty(len(pairs),dtype=np.int32)
        for array in [*arrays,result]:
            address=device_pointer();api(drv,"cuMemAlloc_v2",[ct.POINTER(device_pointer),size])(ct.byref(address),array.nbytes);allocations.append(address)
        for address,array in zip(allocations,arrays):
            api(drv,"cuMemcpyHtoD_v2",[device_pointer,ptr,size])(address,array.ctypes.data,array.nbytes)
        args=(ptr*3)(*[ct.addressof(a) for a in allocations])
        api(drv,"cuLaunchKernel",[ptr,uint,uint,uint,uint,uint,uint,uint,ptr,ptr,ptr])(kernel,len(pairs),1,1,96,1,1,0,None,args,None)
        api(drv,"cuMemcpyDtoH_v2",[ptr,device_pointer,size])(result.ctypes.data,allocations[2],result.nbytes)
        return [round(int(v)/(204*96),4) for v in result],name.value.decode("utf8")
    finally:
        for addr in allocations:api(drv,"cuMemFree_v2",[device_pointer])(addr)
        if module:api(drv,"cuModuleUnload",[ptr])(module)
        api(drv,"cuDevicePrimaryCtxRelease_v2",[integer])(dev)
