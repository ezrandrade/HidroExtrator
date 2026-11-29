def classFactory(iface):
    from .plugin import HidroExtrator
    return HidroExtrator(iface)
