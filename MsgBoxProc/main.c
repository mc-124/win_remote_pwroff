#include <Windows.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <stdbool.h>

#pragma comment(lib, "shell32.lib")
#pragma comment(lib, "user32.lib")

#define FLAG_I 1
#define FLAG_B 2
#define FLAG_M 3
#define FLAG_T 4
#define FLAG_C 5

int WINAPI wWinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPWSTR lpCmdLine, int nCmdShow) {
    int argc = 0;
    LPWSTR* argv = CommandLineToArgvW(GetCommandLineW(), &argc);

    if (!argv) {
        return -1;
    }

    int self_path_len = wcslen(argv[0]);

    int icon_type = -1;
    int button_type = -1;
    int mode = -1;
    const wchar_t *title = NULL;
    const wchar_t *content = NULL;

    if (argc == 1){
        wchar_t* buf = malloc(4096);
        if (!buf) {
            return -2;
        }
        swprintf(buf, 2048, 
            "\r\n\r\n"
            L"Usage: \"%s\" -i <icon_type> -b <button_type> -m <mode> -t <title:string> -c <content:string>\r\n\r\n"
            L"- icon_type: info | warning | error | question\r\n\r\n"
            L"- button_type: ok | okcancel | abortretryignore | yesnocancel | yesno | retrycancel | canceltrycontinue\r\n\r\n"
            L"- mode: topmost | systemmodal\r\n\r\n"
            L"returns: 1:OK, 2:CANCEL, 3:ABORT, 4:RETRY, 5:IGNORE, 6:YES, 7:NO"
            ,
            argv[0]);
        MessageBoxW(0, buf, L"Usage", MB_SYSTEMMODAL);
        LocalFree(argv);
        free(buf);
        return -3;
    }

    uint8_t flags = 0;

    for (int i = 1; i < argc; i++) {
        const wchar_t* s = argv[i];
        
        if (flags == 0 && wcslen(s) == 2) {

            if (!wcscmp(s, L"-i") && icon_type == -1) {
                flags = FLAG_I;
            }
            else if (!wcscmp(s, L"-b") && button_type == -1) {
                flags = FLAG_B;
            }
            else if (!wcscmp(s, L"-m")) {
                flags = FLAG_M;
            }
            else if (!wcscmp(s, L"-t") && title == NULL) {
                flags = FLAG_T;
            }
            else if (!wcscmp(s, L"-c") && content == NULL) {
                flags = FLAG_C;
            }
            else {
                MessageBoxW(0, L"Invalid arguments", L"ERROR", MB_ICONERROR|MB_ICONERROR);
                return -4;
            }
            continue;
        }
        switch (flags) {
        case FLAG_I:
            if (!wcscmp(s, L"info")) {
                icon_type = MB_ICONINFORMATION;
            }
            else if (!wcscmp(s, L"warning")) {
                icon_type = MB_ICONWARNING;
            }
            else if (!wcscmp(s, L"error")) {
                icon_type = MB_ICONERROR;
            }
            else if (!wcscmp(s, L"question")) {
                icon_type = MB_ICONQUESTION;
            }
            else {
                MessageBoxW(0, L"Invalid icon options", L"ERROR", MB_ICONERROR|MB_TOPMOST);
                LocalFree(argv);
                return -5;
            }
            flags = 0;
            break;
        case FLAG_B:
            if (!wcscmp(s, L"ok")) {
                button_type = MB_OK;
            }
            else if (!wcscmp(s, L"okcancel")) {
                button_type = MB_OKCANCEL;
            }
            else if (!wcscmp(s, L"abortretryignore")) {
                button_type = MB_ABORTRETRYIGNORE;
            }
            else if (!wcscmp(s, L"yesnocancel")) {
                button_type = MB_YESNOCANCEL;
            }
            else if (!wcscmp(s, L"yesno")) {
                button_type = MB_YESNO;
            }
            else if (!wcscmp(s, L"retrycancel")) {
                button_type = MB_RETRYCANCEL;
            }
            else if (!wcscmp(s, L"canceltrycontinue")) {
                button_type = MB_CANCELTRYCONTINUE;
            }
            else {
                MessageBoxW(0, L"Invalid button options", L"ERROR", MB_ICONERROR | MB_TOPMOST);
                LocalFree(argv);
                return -6;
            }
            flags = 0;
            break;
        case FLAG_M:
            if (!wcscmp(s, L"topmost")) {
                if (mode == -1) {
                    mode = 0;
                }
                mode |= MB_TOPMOST;
            }
            else if (!wcscmp(s, L"systemmodal")) {
                if (mode == -1) {
                    mode = 0;
                }
                mode |= MB_SYSTEMMODAL;
            }
            else {
                MessageBoxW(0, L"Invalid mode options", L"ERROR", MB_ICONERROR | MB_TOPMOST);
                LocalFree(argv);
                return -7;
            }
            flags = 0;
            break;
        case FLAG_T:
            title = s;
            flags = 0;
            break;
        case FLAG_C:
            content = s;
            flags = 0;
            break;
        }
    }
    if (flags) {
        MessageBoxW(0, L"Invalid arguments", L"ERROR", MB_ICONERROR | MB_TOPMOST);
        return -8;
    }
    if (icon_type == -1) {
        icon_type = 0;
    }
    if (button_type == -1) {
        button_type = 0;
    }
    if (mode == -1) {
        mode = 0;
    }
    if (!title) {
        title = L"";
    }
    if (!content) {
        content = L"";
    }

    int exit_code = MessageBoxW(0, content, title, icon_type | button_type | mode);

    if (exit_code == 0) {
        exit_code = -1;
    }

    LocalFree(argv);

    return exit_code;
}