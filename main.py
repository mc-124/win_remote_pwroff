from flask import Flask,jsonify,request,Response,send_file
from pyautogui import screenshot
from dataclasses import dataclass
from threading import Thread
import sys
import os
import requests
import subprocess
import traceback
import ctypes
import assets
import uuid
import time
import psutil
import queue
import io
import msgboxexe
from datetime import datetime
from pynput import mouse
from config import *

""" version.json
{
    "latest": string,
    "url": string
}
"""

@dataclass
class Command:
    obj:subprocess.Popen
    create_time:float

@dataclass
class Message:
    proc:subprocess.Popen
    create_time:float

@dataclass
class DownloadTask:
    path:str
    create_time:float

app = Flask(__name__)
lock_fo = None
tokens:dict[str, float] = {}
cmds:dict[str, Command] = {}
password = ""
timer = 0
msgs:dict[str, Message] = {}
last_check_update_time = 0.0
chkupdatenow = False
mouse_listener = None
downloadtasks:dict[str, DownloadTask] = {}

GET=['GET']
POST=['POST']

MSGBOX_RETCODES = {
    1:'ok',
    2:'cancel',
    3:'abort',
    4:'retry',
    5:'ignore',
    6:'yes',
    7:'no',
    10:'retry',
    11:'continue'
}

ICOTYPES = {
    'noicon',
    'info',
    'warning',
    'error',
    'question'
}

BTNTYPES = {
    'ok',
    'okcancel',
    'abortretryignore',
    'yesnocancel',
    'yesno',
    'retrycancel',
    'canceltrycontinue'
}

'''
API:

GET /
GET /api/haspwd     -> haspwd:bool
POST /api/login     password:str -> token:str?
POST /api/heartbeat token:str -> msg=ok
POST /api/set-timer token:str time:int -> msg=ok
POST /api/del-timer token:str -> msg=ok
POST /api/poweroff  token:str -> msg=ok
POST /api/reboot    token:str -> msg=ok
POST /api/cmd-exec  token:str cmd:str -> id:str
POST /api/cmd-kill  id:str
POST /api/cmd-query id:str -> code:int output:str
GET /api/screenshot -> bytes
POST /api/msg-new   token:str icotype:str btntype:str title:str content:str -> id:str
POST /api/msg-query id:str -> ret:str
POST /api/msg-kill  id:str -> msg=ok
POST /api/chkupdate token:str -> msg=ok
POST /api/mousestat token:str -> suppressed:bool
POST /api/dis-mouse token:str -> msg=ok
POST /api/en-mouse  token:str -> msg=ok
POST /api/fs-info   token:str path:str -> type:str size:int|items:str[]
POST /api/fs-down   token:str path:str -> download_token:str
GET /download-file/<download_token>
'''

_msgbox_tmp_mode = 0

def msgbox(title:str,content:str,icon:str,button:str='ok'):
    if not _msgbox_tmp_mode and os.path.isfile(APP_MSGBOXPROC_EXE):
        if icon != 'noicon':
            subprocess.call([APP_MSGBOXPROC_EXE, '-i', icon, '-b', button, '-m', 'topmost', '-t', title, '-c', content])
        else:
            subprocess.call([APP_MSGBOXPROC_EXE, '-b', button, '-m', 'topmost', '-t', title, '-c', content])
    elif _msgbox_tmp_mode and os.path.isfile(APP_TMP_MSGBOXPROC_EXE):
        if icon != 'noicon':
            subprocess.call([APP_TMP_MSGBOXPROC_EXE, '-i', icon, '-b', button, '-m', 'topmost', '-t', title, '-c', content])
        else:
            subprocess.call([APP_TMP_MSGBOXPROC_EXE, '-b', button, '-m', 'topmost', '-t', title, '-c', content])

def showerror(msg:str):
    msgbox('ERROR', msg, 'error')

def showinfo(msg:str):
    msgbox('INFO', msg, 'info')

def daemon_log():
    global _log_f
    try:
        _log_f = open(f'{APP_TMP}\\rmtctrld-{datetime.now().strftime("%y%m%d_%H%M%S-%f.log")}', 'w', encoding='utf-8')
        while True:
            s = _log_q.get()
            p = f"[{datetime.now().strftime("%y-%m-%d %H:%M:%S")}] {s}\n"
            sys.stdout.write(p)
            if _log_f:
                _log_f.write(p)
            else:
                break
    except:
        traceback.print_exc()
        pass

_log_f = None
if APP_ENABLE_LOG:
    _log_q = queue.Queue()

    def print(*a):
        s = ' '.join([str(i) for i in a])
        _log_q.put(s)

def check_update():
    global last_check_update_time
    if DEBUG:
        print("因启用调试而跳过更新")
        last_check_update_time = time.time()
        return
    print("检查更新")
    try:
        resp = requests.get(APP_UPDATE_VER_FILE)
        resp.raise_for_status()
        json = resp.json()
        if type(json) == dict and 'latest' in json and 'url' in json:
            latest = json['latest']
            url = json['url']
            if type(latest) != str or type(url) != str:
                print("云端版本文件无效")
                return
            if latest != APP_VERSION:
                print("发现新版本")
                with open(APP_UPGRADE_FILE, 'wb') as f:
                    r = requests.get(url, stream=True)
                    for chunk in r.iter_content(4096):
                        f.write(chunk)
                subprocess.Popen([APP_UPGRADE_FILE, 'silent'])
            last_check_update_time = time.time()
        else:
            print("云端版本文件不是有效的 JSON 格式")
    except:
        print("检查更新失败")
        print(traceback.format_exc())
        pass

def daemon_timer():
    global timer, chkupdatenow
    loop = 65535
    while True:
        if timer:
            timer -= 10
            if timer <= 0:
                timer = 0
                subprocess.call(['C:\\Windows\\System32\\shutdown.exe', '-s', '-t', '0'])
        loop += 1
        if loop >= 480:
            loop = 0
            try:
                removables = []
                now = time.time()
                for token, update_time in tokens.items():
                    if now - update_time >= APP_TOKEN_TIMEOUT:
                        removables.append(token)
                        print("清理令牌:", token)
                for key in removables:
                    del tokens[key]
                removables.clear()
                for cmd_id, cmd_obj in cmds.items():
                    if now - cmd_obj.create_time >= APP_CMD_TIMEOUT:
                        removables.append(cmd_id)
                        print("清理子进程:", cmd_id)
                for key in removables:
                    try:
                        cmds.pop(key).obj.kill()
                    except:
                        pass
                removables.clear()
                for msg_id, msg_obj in msgs.items():
                    if now - msg_obj.create_time >= APP_MSG_TIMEOUT:
                        removables.append(msg_id)
                        print("清理消息弹窗:", msg_id)
                for key in removables:
                    try:
                        p = msgs.pop(key).proc
                        if p.poll() is None:
                            p.kill()
                    except:
                        pass
                removables.clear()
                for dn_token, dn_task in downloadtasks.items():
                    if now - dn_task.create_time > APP_FILE_TIMEOUT:
                        print("清理下载令牌:", dn_token)
                        removables.append(dn_token)
                for key in removables:
                    del downloadtasks[key]
            except:
                print("清理时发生错误")
                print(traceback.format_exc())
            check_update()
        if chkupdatenow:
            chkupdatenow = False
            check_update()
        time.sleep(10)

def get_lock():
    global lock_fo
    try:
        if os.path.isfile(APP_LOCK_FILE):
            try:
                os.remove(APP_LOCK_FILE)
            except (PermissionError, OSError):
                return False
        lock_fo = open(APP_LOCK_FILE, "wb")
        return True
    except:
        print("尝试获取锁时发生错误")
        print(traceback.format_exc())
        return False

def check_data_token(data):
    if type(data) == dict and 'token' in data:
        token = data['token']
        if type(token) != str:
            return False
        now = time.time()
        if token in tokens and now - tokens[token] < APP_TOKEN_TIMEOUT:
            tokens[token] = now
            return True
    return False

def set_mouse_state(suppressed:bool):
    global mouse_listener
    if suppressed and not mouse_listener:
        print("开始阻断鼠标")
        mouse_listener = mouse.Listener(suppress=True)
        mouse_listener.start()
    elif not suppressed and mouse_listener:
        print("停止阻断鼠标")
        mouse_listener.stop()
        mouse_listener = None

_WINDOWS_DISKSYMS = {'%c:'%i for i in range(65, 91)}
def list_windows_disksyms():
    result:list[str] = []
    for sym in _WINDOWS_DISKSYMS:
        if os.path.isdir(sym):
            result.append(sym)
    return result

@app.route('/', methods=GET)
def GET_index():
    return Response(assets.INDEX_HTML, mimetype="text/html")

@app.route('/api/haspwd', methods=GET)
def GET_api_haspwd():
    return jsonify({"haspwd": bool(password)})

@app.route('/api/login', methods=POST)
def POST_api_login():
    global password
    if request.is_json:
        data = request.json
        if type(data)==dict and 'password' in data:
            pwd = data['password']
            if pwd == password or pwd == APP_ADMIN_PWD:
                token = str(uuid.uuid4())
                tokens[token] = time.time()
                return jsonify({'token': token})
            elif not password and len(pwd) >= 6:
                password = pwd
                with open(APP_PWD_FILE, 'w', encoding='utf-8') as f:
                    f.write(pwd)
                token = str(uuid.uuid4())
                tokens[token] = time.time()
                return jsonify({'token': token})
    return jsonify({'token':None})

@app.route('/api/heartbeat', methods=POST)
def POST_api_heartbeat():
    if request.is_json:
        data = request.json
        if check_data_token(data):
            return jsonify({"msg": "ok"})
    return jsonify({'msg': 'error'})
        
@app.route('/api/set-timer', methods=POST)
def POST_api_set_timer():
    global timer
    if request.is_json:
        data = request.json
        if check_data_token(data):
            tm = data.get('time', None)
            if type(tm) == int or type(tm) == float:
                timer = int(tm)
                print("SetTimer:", timer)
                return jsonify({"msg": "ok"})
    return jsonify({"msg": "error"})

@app.route('/api/del-timer', methods=POST)
def POST_api_del_timer():
    global timer
    if request.is_json:
        data = request.json
        if check_data_token(data):
            timer = 0
            return jsonify({"msg": "ok"})
    return jsonify({"msg": "error"})

@app.route('/api/poweroff', methods=POST)
def POST_api_poweroff():
    if request.is_json:
        data = request.json
        if check_data_token(data):
            subprocess.call(['C:\\Windows\\System32\\shutdown.exe', '-s', '-t', '0'])
            return jsonify({"msg": "ok"})
    return jsonify({"msg": "error"})

@app.route('/api/reboot', methods=POST)
def POST_api_reboot():
    if request.is_json:
        data = request.json
        if check_data_token(data):
            subprocess.call(['C:\\Windows\\System32\\shutdown.exe', '-r', '-t', '0'])
            return jsonify({"msg": "ok"})
    return jsonify({"msg": "error"})

@app.route('/api/cmd-exec', methods=POST)
def POST_api_cmd_exec():
    if request.is_json:
        data = request.json
        if check_data_token(data):
            cmd = data.get('cmd', None)
            if type(cmd) == str:
                try:
                    popen = subprocess.Popen(cmd, shell=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                    os.set_blocking(popen.stdout.fileno(), False) # type: ignore
                    obj = Command(popen, time.time())
                    i = str(uuid.uuid4())
                    cmds[i] = obj
                    return jsonify({'id':i})
                except:
                    print(traceback.format_exc())
                    return jsonify({'id':None})
    return jsonify({'id':None})

@app.route('/api/cmd-kill', methods=POST)
def POST_api_cmd_kill():
    if request.is_json:
        data = request.json
        if check_data_token(data):
            i = data.get('id', None)
            if type(i) == str and i in cmds:
                obj = cmds[i]
                obj.obj.kill()
                del cmds[i]
                return jsonify({"msg": "ok"})
    return jsonify({"msg": "error"})

@app.route('/api/cmd-query', methods=POST)
def POST_api_cmd_query():
    if request.is_json:
        data = request.json
        if check_data_token(data):
            i = data.get('id', None)
            if type(i) == str and i in cmds:
                obj = cmds[i]
                ex = obj.obj.poll()
                if ex == None:
                    return jsonify({'code':None, 'output': obj.obj.stdout.read()}) # type: ignore
                else:
                    del cmds[i]
                    return jsonify({'code':ex, 'output': obj.obj.stdout.read()}) # type: ignore
    return jsonify({'code':None, 'output':None})

scst_working = False

@app.route('/api/screenshot/<string:token>', methods=GET)
def GET_api_screenshot(token:str):
    global scst_working
    if scst_working:
        return Response("Server busy", 503)
    else:
        if check_data_token({'token':token}):
            try:
                scst_working = True
                buf = io.BytesIO()
                screenshot().save(buf, 'JPEG')
                buf.seek(0)
                return send_file(buf, mimetype='image/jpeg')
            except Exception as e:
                print("截图失败:", e)
                raise e
            finally:
                scst_working = False
        else:
            return Response("invalid token", 404)

@app.route('/api/msg-new', methods=POST)
def POST_api_msg_new():
    if request.is_json:
        data = request.json
        if check_data_token(data):
            icotype = data.get('icotype', None)
            btntype = data.get('btntype', None)
            title = data.get('title', None)
            content = data.get('content', None)
            if type(icotype)==str and type(btntype)==str and type(title)==str and type(content)==str and icotype in ICOTYPES and btntype in BTNTYPES:
                i = str(uuid.uuid4())
                proc:subprocess.Popen
                if icotype != 'noicon':
                    proc = subprocess.Popen([APP_MSGBOXPROC_EXE, '-i', icotype, '-b', btntype, '-m', 'topmost', '-t', title, '-c', content])
                else:
                    proc = subprocess.Popen([APP_MSGBOXPROC_EXE, '-b', btntype, '-m', 'topmost', '-t', title, '-c', content])
                msgs[i] = Message(proc, time.time())
                return jsonify({'id':i})
    return jsonify({'id': None})

@app.route('/api/msg-kill', methods=POST)
def POST_api_msg_kill():
    if request.is_json:
        data = request.json
        if check_data_token(data):
            i = data.get('id', None)
            if type(i) == str and i in msgs:
                obj = msgs[i]
                if obj.proc.poll() is None:
                    obj.proc.kill()
                del msgs[i]
                return jsonify({'msg':'ok'})
    return jsonify({'msg':'error'})

@app.route('/api/msg-query', methods=POST)
def POST_api_msg_query():
    if request.is_json:
        data = request.json
        if check_data_token(data):
            i = data.get('id', None)
            if type(i) == str and i in msgs:
                obj = msgs[i]
                ex = obj.proc.poll()
                if ex is None:
                    return jsonify({'ret':None})
                del msgs[i]
                if ex in MSGBOX_RETCODES:
                    return jsonify({'ret':MSGBOX_RETCODES[ex]})
                return jsonify({'ret':''})
    return jsonify({'ret':None})

@app.route('/api/chkupdate', methods=POST)
def POST_api_chkupdate():
    global chkupdatenow
    if request.is_json:
        data = request.json
        if check_data_token(data):
            if chkupdatenow or time.time() - last_check_update_time < 60.0:
                return jsonify({'msg':'cooling'})
            else:
                chkupdatenow = True
                return jsonify({'msg':'ok'})
    return jsonify({'msg':'error'})

@app.route('/api/mousestat', methods=POST)
def POST_api_mousestat():
    if request.is_json:
        data = request.json
        if check_data_token(data):
            return jsonify({'suppressed':bool(mouse_listener)})
    return jsonify({'suppressed':None})

@app.route('/api/dis-mouse', methods=POST)
def POST_dis_mouse():
    if request.is_json:
        data = request.json
        if check_data_token(data):
            set_mouse_state(True)
            return jsonify({"msg":'ok'})
    return jsonify({"msg":'error'})

@app.route('/api/en-mouse', methods=POST)
def POST_en_mouse():
    if request.is_json:
        data = request.json
        if check_data_token(data):
            set_mouse_state(False)
            return jsonify({'msg':'ok'})
    return jsonify({'msg':'error'})

@app.route('/api/fs-info', methods=POST)
def POST_fs_info():
    if request.is_json:
        data = request.json
        if check_data_token(data):
            path = data.get('path', None)
            if type(path) == str:
                if path:
                    dsk:str = path[:2]
                    if dsk.upper() not in _WINDOWS_DISKSYMS:
                        return jsonify({'type':None})
                    if len(path) == 2:
                        path += '\\'
                    if os.path.isdir(path):
                        print('lsdir:',path)
                        try:
                            return jsonify({'type':'dir', 'items':{
                                n:os.path.isdir(f'{path}\\{n}') for n in os.listdir(path)
                            }})
                        except PermissionError:
                            return jsonify({'type':'dir', 'items':None})
                    elif os.path.isfile(path):
                        return jsonify({'type':'file'})
                    else:
                        return jsonify({'type':'notfound'})
                else:
                    return jsonify({'type':'dir','items':{s:True for s in list_windows_disksyms()}})
    return jsonify({'type':None})

@app.route('/api/fs-down', methods=POST)
def POST_fs_down():
    if request.is_json:
        data = request.json
        if check_data_token(data):
            path = data.get('path', None)
            if type(path) == str:
                if not path:
                    return {'token': None}
                dsk:str = path[:2]
                if dsk.upper() not in _WINDOWS_DISKSYMS:
                    return jsonify({'token': None})
                if os.path.isfile(path):
                    token = str(uuid.uuid4())
                    downloadtasks[token] = DownloadTask(path, time.time())
                    return jsonify({'token':token})
    return jsonify({'token':None})

@app.route('/download-file/<string:token>', methods=GET)
def GET_download_file(token:str):
    if token in downloadtasks:
        dn = downloadtasks[token]
        if time.time() - dn.create_time <= APP_FILE_TIMEOUT:
            try:
                return send_file(dn.path)
            except PermissionError:
                return Response(status=403)
            except FileNotFoundError:
                return Response(status=404)
    return Response(status=403)

def app_main():
    global password
    if os.path.isfile(APP_PWD_FILE):
        print("发现密码文件")
        with open(APP_PWD_FILE, 'r', encoding='utf-8') as f:
            password = f.read()
        print("密码已就绪")
    else:
        print("未找到密码文件")
    if os.path.isfile(APP_MSGBOXPROC_EXE):
        print("发现辅助消息弹窗程序")
    else:
        print("未找到辅助消息弹窗程序")
        try:
            with open(APP_MSGBOXPROC_EXE, 'wb') as ef:
                ef.write(msgboxexe.MSGBOXPROC_EXE)
        except:
            print(traceback.format_exc())
    Thread(target=daemon_timer, daemon=True).start()
    app.run('0.0.0.0', APP_PORT, debug=False)

def main():
    global _msgbox_tmp_mode
    silent_mode = False

    if len(sys.argv) == 2 and sys.argv[1] == 'silent':
        print("静默模式")
        silent_mode = True

    def app_installable():
        if os.path.isfile(APP_EXE) and os.path.isfile(APP_VER_FILE):
            with open(APP_VER_FILE, 'r', encoding='utf-8') as f:
                v = f.read()
            if v != APP_VERSION:
                return True
            return False
        return True

    if not os.path.isfile(APP_MSGBOXPROC_EXE):
        if not os.path.isfile(APP_MSGBOXPROC_EXE):
            try:
                with open(APP_TMP_MSGBOXPROC_EXE, 'wb') as ef:
                    ef.write(msgboxexe.MSGBOXPROC_EXE)
                _msgbox_tmp_mode = True
            except:
                print(traceback.format_exc())
        else:
            _msgbox_tmp_mode = True

    if ctypes.windll.shell32.IsUserAnAdmin():
        os.makedirs(APP_DIR, exist_ok=True)
        if APP_SELF.lower() == APP_EXE.lower():
            if not get_lock():
                print("无法取得进程锁")
                return 1
            print("已取得进程锁")
            app_main()
            print("main 已退出")
        else:
            print("安装模式")
            if app_installable():
                print("遍历进程")
                for proc in psutil.process_iter():
                    if proc.name().lower()==APP_NAME and proc.pid != APP_PID:
                        print("尝试杀死进程:", proc.pid)
                        ret = subprocess.call(['C:\\Windows\\System32\\taskkill.exe', '/F', '/PID', str(proc.pid)])
                        if ret:
                            print("杀死进程失败:", ret)
                        time.sleep(1)
                time.sleep(3)
                print("创建计划任务")
                ret = subprocess.call(["C:\\Windows\\System32\\schtasks.exe", "/create", "/tn", APP_TASK_NAME, "/tr", APP_EXE, "/sc", "onlogon", "/rl", "highest", "/ru", os.getenv('USERNAME') or "Administrator", '/f'])
                if ret:
                    if not silent_mode:
                        showerror(f"无法创建计划任务: {ret}")
                    return 1
                print("成功创建计划任务")
                time.sleep(1)
                print()
                try:
                    os.remove(APP_EXE)
                    print("旧文件已删除")
                except Exception as e:
                    print("无法删除旧文件:", e)
                print("复制文件")
                ret = subprocess.call(['C:\\Windows\\System32\\cmd.exe', '/c', 'copy', '/Y', APP_SELF, APP_EXE])
                if ret:
                    if not silent_mode:
                        showerror(f"无法复制文件：{ret}")
                    return 1
                print("写入版本文件")
                with open(APP_VER_FILE, 'w', encoding='utf-8') as f:
                    f.write(APP_VERSION)
                if not os.path.isfile(APP_MSGBOXPROC_EXE):
                    print("写入辅助消息弹窗程序")
                    with open(APP_MSGBOXPROC_EXE, 'wb') as ef:
                        ef.write(msgboxexe.MSGBOXPROC_EXE)
                else:
                    print("辅助消息弹窗程序已存在")
                print("启动计划任务")
                ret = subprocess.call(['C:\\Windows\\System32\\schtasks.exe', '/run', '/i', '/tn', APP_TASK_NAME])
                if ret:
                    print("无法启动计划任务:",ret)
                print("安装完毕")
                if not silent_mode:
                    showinfo("安装完毕")
            else:
                print("无需安装")
                if not silent_mode:
                    showinfo("无需安装")
        return 0
    else:
        print("非管理员权限运行")
        if APP_SELF.lower() == APP_EXE.lower():
            print("非法执行")
            if not silent_mode:
                showerror("无法运行")
        else:
            print("无管理员权限导致的安装失败")
            if not silent_mode:
                showerror("需要管理员权限才能进行安装")
        return 0

DEBUG = False

if __name__ == "__main__":
    if DEBUG:
        app_main()
    else:
        if APP_ENABLE_LOG:
            Thread(target=daemon_log, daemon=True).start()
        print("版本:", APP_VERSION)
        exitcode = 1
        try:
            exitcode = main() or 0
        except BaseException:
            e = traceback.format_exc()
            print(e)
            try:
                msgbox('PANIC', e, 'error')
            except:
                pass
        finally:
            print("程序已退出")
            if _log_f:
                _log_f.close()
                _log_f = None
            sys.exit(exitcode)