print("Updating assets.py")
with open('.\\index.html','r',encoding='utf-8') as hf, open('.\\assets.py', 'w', encoding='utf-8') as pyf:
    pyf.write(f"# Auto generate file\nINDEX_HTML={repr(hf.read())}")
    