// MODULE.SL - #MODULE: functions in 8K pages, swapped into a window.
// Modules 0 and 1 share the window C000H-DFFFH (MMU6); ZXN_MODULE(n) puts
// module n's page there before its functions are called. CNT is module 0's
// own variable: it is in page 40 and stays while module 1 is in the window.
// Module 2 is at 2000H-3FFFH (MMU1): 0000H-3FFFH is RAM (CONST __LOWRAM).
// The main program's WORK and stack are moved out of C000H-DFFFH.
// (slang's examples/zxn/MODULE.SL, with the window's page shown.)
CONST __NOROM = 1;
CONST __LOWRAM = 30;              // 0000H-1FFFH: page 30, 2000H-3FFFH: page 31
CONST __STACKTOP = $C000;
WORK $A000;
VAR R, K, I;

MAIN()
BEGIN
  FOR I = 0 TO 6143 BEGIN MEM[$4000 + I] = 0; END;    // black on white
  FOR I = 0 TO 767 BEGIN MEM[$5800 + I] = $38; END;   // (slangc's NEX does not clear it)
  PRINT("MODULE SAMPLE", /, /);
  ZXN_MODULE(0);                  // module 0 (page 40) at C000H
  R = TENX(3);
  PRINT("TENX(3)=", R, "  MMU6=", ZXN_READ_REG($56), /);
  ZXN_MODULE(1);                  // module 1 (page 41) instead
  R = HUNDX(3);
  PRINT("HUNDX(3)=", R, "  MMU6=", ZXN_READ_REG($56), /);
  ZXN_MODULE(0);                  // module 0 again: CNT is still there
  R = TENX(5);
  PRINT("TENX(5)=", R, " CALLS=", TENCALLS(), /);
  ZXN_MODULE(2);                  // module 2 (page 33) at 2000H
  R = LOWX(7);
  PRINT("LOWX(7)=", R, "  MMU1=", ZXN_READ_REG($51), /, /);
  PRINT("PRESS A KEY", /);
  K = INKEY(1);
END;

#MODULE $C000 PAGE 40
VAR CNT;
TENX(X) BEGIN CNT++; RETURN X * 10 + 1; END;
TENCALLS() BEGIN RETURN CNT; END;
#END

#MODULE $C000 PAGE 41
HUNDX(X) BEGIN RETURN X * 100 + 2; END;
#END

#MODULE $2000 PAGE 33
LOWX(X) BEGIN RETURN X * 1000 + 3; END;
#END
