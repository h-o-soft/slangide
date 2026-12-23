; CRC-16/CCITT-FALSE over one 8 KiB aligned page at HL. Result DE.
PageCRC:
 LD DE,0FFFFH
CrcByte:
 LD A,(HL)
 XOR D
 LD D,A
 LD B,8
CrcBit:
 SLA E
 RL D
 JR NC,CrcNext
 LD A,D
 XOR 10H
 LD D,A
 LD A,E
 XOR 21H
 LD E,A
CrcNext:
 DJNZ CrcBit
 INC HL
 LD A,H
 AND 31
 OR L
 JR NZ,CrcByte
 RET
