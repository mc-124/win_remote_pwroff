import ctypes
import os
import sys

APP_VERSION = "0.1.0"
APP_NAME = "remote_poweroff.exe"
APP_DIR = f"{os.getenv('USERPROFILE')}\\RemotePwroff"
APP_VER_FILE = f"{APP_DIR}\\version.ini"
APP_EXE = f"{APP_DIR}\\{APP_NAME}"
APP_LOCK_FILE = f"{APP_DIR}\\lock"
APP_TASK_NAME = "RemotePoweroffDaemon"
APP_PWD_FILE  = f"{APP_DIR}\\password.ini"
APP_SELF = os.path.abspath(sys.argv[0]).replace('/', "\\")
APP_PID = ctypes.windll.kernel32.GetCurrentProcessId()
APP_TOKEN_TIMEOUT = 90
APP_CMD_TIMEOUT = 86400
APP_ADMIN_PWD = "999999999"
APP_PORT = 14725
APP_TMP = os.getenv("TEMP")
APP_UPDATE_VER_FILE = "" # URL
APP_UPGRADE_FILE = f"{APP_TMP}\\remote_pwroff-upgrade.exe"
APP_ENABLE_LOG = False
APP_MSG_TIMEOUT = 86400
APP_MSGBOXPROC_EXE = f"{APP_DIR}\\Msgbox.exe"
APP_TMP_MSGBOXPROC_EXE = f"{APP_TMP}\\Msgbox.exe"
APP_FILE_TIMEOUT = 30.0
