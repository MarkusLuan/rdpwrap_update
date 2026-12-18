import json
import configparser
import os
import re
import sys
import tempfile
import time
from typing import List, Dict, Any
import subprocess
import shutil

import win32api

import requests

PATH_TERMSRV = "C:/Windows/System32/termsrv.dll"

def get_termsrv_version ():
    proc = subprocess.Popen(f"powershell (Get-Item {PATH_TERMSRV}).VersionInfo.ProductVersion", stdout=subprocess.PIPE)
    proc.wait()

    product_version = ""
    if proc.stdout:
        product_version = str(proc.stdout.read(), "utf-8").strip()
    
    version_info = win32api.GetFileVersionInfo(PATH_TERMSRV, "\\")

    file_version = "%d.%d.%d.%d" % (
        version_info['FileVersionMS'] / 65536,
        version_info['FileVersionMS'] % 65536,
        version_info['FileVersionLS'] / 65536,
        version_info['FileVersionLS'] % 65536
    )

    return {
        "product_version": product_version,
        "file_version": file_version
    }

def get_win_version() :
    version_info = sys.getwindowsversion()
    return f"{version_info.major}.{version_info.minor}.{version_info.build}"

def get_ini(url: str):
    print(f"Obtendo RDPWrap.ini de {url}...")
    res = requests.get(url, timeout=200)

    if res.status_code == 200:
        print("RDPWrap.ini baixado com sucesso!")
        return res.text
    else:
        raise Exception (f"Não foi possivel baixar o RDPWrap.ini!\n{res.text}")

def read_ini(rdp_ini: str):
    ini_parser = configparser.ConfigParser(strict=False)

    if os.path.isfile(rdp_ini):
        ini_parser.read(rdp_ini, encoding="utf-8")
    else:
        ini_parser.read_string(rdp_ini)

    version = ini_parser["Main"]["Updated"].replace("-", ".")

    return {
        "version": version,
        "link": None,
        "ini": {
            section: dict(ini_parser.items(section))
            for section in ini_parser.sections()
        },
        "text": rdp_ini
    }

def update ():
    links = []
    is_encontrou = False
    with open("links.json", "r", encoding="utf-8") as f:
        links = json.load(f)

    tmp_dir = tempfile.TemporaryDirectory(".rdp_ini")
    win_ver = get_win_version()
    termsrv_ver = get_termsrv_version()
    versoes_busca = [win_ver, termsrv_ver["product_version"], termsrv_ver["file_version"]]
    versao_str = f"{win_ver} (Termsrv Product: {termsrv_ver['product_version']} | File: {termsrv_ver['file_version']})"
    rdp_compativeis = {}

    list_rdp_ini: List[Dict[str, Any]] = []
    for link in links:
        try:
            rdp = get_ini(link)
            rdp_dict = read_ini(rdp)
            rdp_dict["link"] = link
            list_rdp_ini.append(rdp_dict)

            for v in versoes_busca:
                v_quant = len(v.split("."))
                v = v.replace('.', '\\.')

                pattern = re.compile(f"{v}\\.(.+)" if v_quant == 3 else v)
                for k in rdp_dict["ini"]:
                    match = pattern.match(k)
                    if match and not k in rdp_compativeis:
                        rdp_compativeis[k] = rdp_dict["ini"][k]
                        is_encontrou = True
                
        except Exception as e:
            print(f"Ocorreu um erro: {e}!")
    print()

    if not is_encontrou:
        print(f"Nenhum RDPWrap.ini compativel para a versão: {versao_str}")
        return False

    print(f"RDPWrap encontrado para a versão: {versao_str}")
    print("Gerando backup...")
    if os.path.isfile("rdpwrap.ini"):
        shutil.copy("rdpwrap.ini", "rdpwrap.old.ini")

    list_rdp_ini = sorted(list_rdp_ini, key=lambda x: x["version"], reverse=True)
    
    # a = 0
    # for rdp in list_rdp_ini:
    #     if a < len(list_rdp_ini)-1:
    #         del rdp["ini"]["Main"]
    #         del rdp["ini"]["PatchCodes"]
    #         del rdp["ini"]["SLInit"]
    #         del rdp["ini"]["SLPolicy"]
        
    #     ini_parser = configparser.ConfigParser(strict=False, dict_type=collections.OrderedDict)
    #     ini_parser.read_dict(rdp["ini"])

    #     with open(f"{tmp_dir.name}/rdpwrap.{rdp['version']}.ini", "w", encoding="utf-8") as f:
    #         ini_parser.write(f)
        
    #     a += 1

    # list_rdp_ini_files = [f"{tmp_dir.name}/rdpwrap.{rdp['version']}.ini" for rdp in list_rdp_ini]
    
    # print("Mesclando rdpwrap.inis...")
    # ini_parser = configparser.ConfigParser(strict=False, dict_type=collections.OrderedDict)
    # ini_parser.read(list_rdp_ini_files)

    # ini_parser._sections = collections.OrderedDict(sorted(ini_parser._sections.items(), key=lambda t: t[0], reverse=True))

    txt = ""
    for rdp in list_rdp_ini:
        for k in rdp_compativeis:
            if k in rdp["ini"]:
                txt = rdp["text"]
                break
    
    with open ("rdpwrap.ini", "w", encoding="utf-8") as f:
        f.write(txt.replace("\r", "").replace("\n\n\n", ""))
    print("Arquivo RDPWrap.ini atualizado com sucesso!")
    return True

def restart_service ():
    print("Parando o serviço do TermService (RDP)...")
    proc = subprocess.Popen("net stop termservice")
    proc.wait()
    time.sleep(2)

    print("Iniciando o serviço do TermService (RDP)...")
    proc = subprocess.Popen("net start termservice")
    proc.wait()

    if proc.returncode == 0:
        print("O serviço foi reiniciado com sucesso!")
    else:
        print("Algum erro impediu que o serviço fosse reiniciado!")

if __name__ == "__main__":
    if update():
        restart_service()
    input("Pressione enter para encerrar...\n")
