import ctypes,os
class F(ctypes.Structure): _fields_=[("cb",ctypes.c_ulong),("n",ctypes.c_ulong),("x",ctypes.c_short),("y",ctypes.c_short),("fam",ctypes.c_uint),("w",ctypes.c_uint),("face",ctypes.c_wchar*32)]
k=ctypes.windll.kernel32; k.GetStdHandle.restype=ctypes.c_void_p
f=F(ctypes.sizeof(F),0,0,34,54,400,"Consolas"); k.SetCurrentConsoleFontEx(ctypes.c_void_p(k.GetStdHandle(-11)),False,ctypes.byref(f)); os.system("mode con cols=92 lines=24"); os.system("title O banco por dentro")
import sqlite3
from pathlib import Path
b=sqlite3.connect("file:"+(Path(__file__).resolve().parent/"banco/transcritor.db").as_posix()+"?mode=ro",uri=True)
L=b.execute("select id,nome_arquivo,criado_em,texto from transcricoes where status='pronto' order by id desc limit 8").fetchall()
c=lambda t,n:(str(t).replace("\n"," ")[:n-1]).ljust(n)
print("\n  Tabela: transcricoes\n"); print("  "+c("numero",8)+c("arquivo",30)+c("data",18)+c("texto",30)); print("  "+"-"*84)
for i,n,d,t in L: print("  "+c(i,8)+c(n,30)+c(d,18)+c(t,30)+"\n")
