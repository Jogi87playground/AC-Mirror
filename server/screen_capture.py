# -*- coding: utf-8 -*-
"""Zrzut ekranu Windows (GDI + GDI+ przez ctypes) — szybki, z kursorem, bez okna konsoli."""
import ctypes
import threading
from ctypes import wintypes

_lock = threading.Lock()
_gdip_token = None

SRCCOPY = 0x00CC0020
CAPTUREBLT = 0x40000000
HALFTONE = 4
DI_NORMAL = 3
CURSOR_SHOWING = 1


class GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_uint32), ("Data2", ctypes.c_uint16),
                ("Data3", ctypes.c_uint16), ("Data4", ctypes.c_ubyte * 8)]


class EncoderParameter(ctypes.Structure):
    _fields_ = [("Guid", GUID), ("NumberOfValues", ctypes.c_ulong),
                ("Type", ctypes.c_ulong), ("Value", ctypes.c_void_p)]


class EncoderParameters(ctypes.Structure):
    _fields_ = [("Count", ctypes.c_uint), ("Parameter", EncoderParameter * 1)]


class GdiplusStartupInput(ctypes.Structure):
    _fields_ = [("GdiplusVersion", ctypes.c_uint32), ("DebugEventCallback", ctypes.c_void_p),
                ("SuppressBackgroundThread", wintypes.BOOL), ("SuppressExternalCodecs", wintypes.BOOL)]


class CURSORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("hCursor", wintypes.HANDLE), ("ptScreenPos", wintypes.POINT)]


class ICONINFO(ctypes.Structure):
    _fields_ = [("fIcon", wintypes.BOOL), ("xHotspot", wintypes.DWORD), ("yHotspot", wintypes.DWORD),
                ("hbmMask", wintypes.HBITMAP), ("hbmColor", wintypes.HBITMAP)]


def _guid(text):
    g = GUID()
    ctypes.windll.ole32.CLSIDFromString(ctypes.c_wchar_p(text), ctypes.byref(g))
    return g


_api = None


def _load():
    global _api
    if _api is not None:
        return _api
    u32 = ctypes.windll.user32
    gdi = ctypes.windll.gdi32
    ole = ctypes.windll.ole32
    k32 = ctypes.windll.kernel32
    gp = ctypes.windll.gdiplus
    HDC, HGDI = wintypes.HDC, wintypes.HGDIOBJ
    u32.GetDC.restype = HDC
    u32.GetDC.argtypes = [wintypes.HWND]
    u32.ReleaseDC.argtypes = [wintypes.HWND, HDC]
    u32.GetSystemMetrics.argtypes = [ctypes.c_int]
    u32.GetCursorInfo.argtypes = [ctypes.POINTER(CURSORINFO)]
    u32.GetIconInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(ICONINFO)]
    u32.DrawIconEx.argtypes = [HDC, ctypes.c_int, ctypes.c_int, wintypes.HANDLE, ctypes.c_int,
                               ctypes.c_int, wintypes.UINT, wintypes.HBRUSH, wintypes.UINT]
    gdi.CreateCompatibleDC.restype = HDC
    gdi.CreateCompatibleDC.argtypes = [HDC]
    gdi.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    gdi.CreateCompatibleBitmap.argtypes = [HDC, ctypes.c_int, ctypes.c_int]
    gdi.SelectObject.restype = HGDI
    gdi.SelectObject.argtypes = [HDC, HGDI]
    gdi.SetStretchBltMode.argtypes = [HDC, ctypes.c_int]
    gdi.SetBrushOrgEx.argtypes = [HDC, ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
    gdi.StretchBlt.argtypes = [HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                               HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
    gdi.DeleteObject.argtypes = [HGDI]
    gdi.DeleteDC.argtypes = [HDC]
    ole.CreateStreamOnHGlobal.argtypes = [ctypes.c_void_p, wintypes.BOOL, ctypes.POINTER(ctypes.c_void_p)]
    ole.GetHGlobalFromStream.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    k32.GlobalSize.restype = ctypes.c_size_t
    k32.GlobalSize.argtypes = [ctypes.c_void_p]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [ctypes.c_void_p]
    k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    gp.GdiplusStartup.argtypes = [ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(GdiplusStartupInput), ctypes.c_void_p]
    gp.GdipCreateBitmapFromHBITMAP.argtypes = [wintypes.HBITMAP, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    gp.GdipSaveImageToStream.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(GUID),
                                         ctypes.POINTER(EncoderParameters)]
    gp.GdipDisposeImage.argtypes = [ctypes.c_void_p]
    _api = (u32, gdi, ole, k32, gp)
    return _api


def _release_com(ptr):
    try:
        vtbl = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])
        release(ptr)
    except Exception:
        pass


def screen_size():
    if not hasattr(ctypes, "windll"):
        return 0, 0
    u32 = _load()[0]
    return u32.GetSystemMetrics(0), u32.GetSystemMetrics(1)


def cursor_pos_normalized():
    try:
        if not hasattr(ctypes, "windll"):
            return None
        u32 = _load()[0]
        ci = CURSORINFO()
        ci.cbSize = ctypes.sizeof(CURSORINFO)
        if not u32.GetCursorInfo(ctypes.byref(ci)):
            return None
        sw, sh = screen_size()
        if sw <= 0 or sh <= 0:
            return None
        return ci.ptScreenPos.x / sw, ci.ptScreenPos.y / sh
    except Exception:
        return None


def capture_jpeg(max_width=1280, quality=70, draw_cursor=True):
    global _gdip_token
    if not hasattr(ctypes, "windll"):
        return None
    with _lock:
        u32, gdi, ole, k32, gp = _load()
        if _gdip_token is None:
            tok = ctypes.c_size_t()
            si = GdiplusStartupInput(1, None, False, False)
            if gp.GdiplusStartup(ctypes.byref(tok), ctypes.byref(si), None) != 0:
                return None
            _gdip_token = tok
        sw, sh = screen_size()
        if sw <= 0 or sh <= 0:
            return None
        if sw > max_width:
            dw = int(max_width)
            dh = max(1, int(sh * dw / sw))
        else:
            dw, dh = sw, sh
        scr = u32.GetDC(None)
        mem = gdi.CreateCompatibleDC(scr)
        bmp = gdi.CreateCompatibleBitmap(scr, dw, dh)
        old = gdi.SelectObject(mem, bmp)
        stream = ctypes.c_void_p()
        gbmp = ctypes.c_void_p()
        try:
            if (dw, dh) != (sw, sh):
                gdi.SetStretchBltMode(mem, HALFTONE)
                gdi.SetBrushOrgEx(mem, 0, 0, None)
            gdi.StretchBlt(mem, 0, 0, dw, dh, scr, 0, 0, sw, sh, SRCCOPY | CAPTUREBLT)
            if draw_cursor:
                _draw_cursor(u32, gdi, mem, dw / sw)
            gdi.SelectObject(mem, old)
            old = None
            if gp.GdipCreateBitmapFromHBITMAP(bmp, None, ctypes.byref(gbmp)) != 0:
                return None
            if ole.CreateStreamOnHGlobal(None, True, ctypes.byref(stream)) != 0:
                return None
            q = ctypes.c_ulong(max(10, min(95, int(quality))))
            params = EncoderParameters()
            params.Count = 1
            params.Parameter[0].Guid = _guid("{1D5BE4B5-FA4A-452D-9CDD-5DB35105E7EB}")
            params.Parameter[0].NumberOfValues = 1
            params.Parameter[0].Type = 4
            params.Parameter[0].Value = ctypes.cast(ctypes.byref(q), ctypes.c_void_p)
            jpeg = _guid("{557CF401-1A04-11D3-9A73-0000F81EF32E}")
            if gp.GdipSaveImageToStream(gbmp, stream, ctypes.byref(jpeg), ctypes.byref(params)) != 0:
                return None
            hg = ctypes.c_void_p()
            if ole.GetHGlobalFromStream(stream, ctypes.byref(hg)) != 0:
                return None
            size = k32.GlobalSize(hg)
            p = k32.GlobalLock(hg)
            try:
                return ctypes.string_at(p, size)
            finally:
                k32.GlobalUnlock(hg)
        finally:
            if gbmp:
                gp.GdipDisposeImage(gbmp)
            if stream:
                _release_com(stream)
            if old is not None:
                gdi.SelectObject(mem, old)
            gdi.DeleteObject(bmp)
            gdi.DeleteDC(mem)
            u32.ReleaseDC(None, scr)


def _draw_cursor(u32, gdi, hdc, scale):
    try:
        ci = CURSORINFO()
        ci.cbSize = ctypes.sizeof(CURSORINFO)
        if not u32.GetCursorInfo(ctypes.byref(ci)) or not (ci.flags & CURSOR_SHOWING) or not ci.hCursor:
            return
        ii = ICONINFO()
        hx = hy = 0
        if u32.GetIconInfo(ci.hCursor, ctypes.byref(ii)):
            hx, hy = ii.xHotspot, ii.yHotspot
            if ii.hbmMask:
                gdi.DeleteObject(ii.hbmMask)
            if ii.hbmColor:
                gdi.DeleteObject(ii.hbmColor)
        x = int(ci.ptScreenPos.x * scale) - hx
        y = int(ci.ptScreenPos.y * scale) - hy
        u32.DrawIconEx(hdc, x, y, ci.hCursor, 0, 0, 0, None, DI_NORMAL)
    except Exception:
        pass
