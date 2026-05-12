import winreg
import os

def get_windows_proxy():
    """
    Récupère automatiquement le proxy configuré dans Windows Internet Settings.
    """
    try:
        reg = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
        )
        proxy_enable, _ = winreg.QueryValueEx(reg, "ProxyEnable")
        if proxy_enable:
            proxy_server, _ = winreg.QueryValueEx(reg, "ProxyServer")
            if proxy_server:
                if not proxy_server.startswith("http"):
                    proxy_server = f"http://{proxy_server}"
                print(f"🔧 Proxy détecté : {proxy_server}")
                return {
                    "http": proxy_server,
                    "https": proxy_server
                }
    except Exception as e:
        print(f"⚠️  Impossible de lire le proxy Windows : {e}")
    return None