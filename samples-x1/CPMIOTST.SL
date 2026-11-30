/*
  CPMIOTST.SL - File I/O test sample (FOPEN/FPUTC/FGETC/FREAD/FCLOSE)
  Creates and overwrites TEST.DAT, AAA.DAT, and BBB.DAT in the current
  folder: run it in a folder that does not contain files with those names.
  On X1 (LSX-Dodgers), files are read and written in bytes rather than
  128-byte records, so both FREAD calls return 200. The record alignment,
  zero padding, and buffer flushing notes below describe CP/M behaviour.

  Test 1: write 200 bytes with FPUTC
    - auto-flushes 1 record at I=128
    - FCLOSE flushes the remaining 72 dirty bytes
    - remaining 56 bytes in the buffer are zero-padded (no stale data)
  Test 2: reopen the same file number and read 200 bytes with FGETC
    - reopen in read mode (close before switching from write to read)
    - expected: values 0..199 in order
  Test 3: FREAD multi-record (record-aligned, 256 bytes = 2 records)
    - expected: 256 on CP/M, 200 on X1
  Test 4: FREAD partial (200 bytes = 1.56 records)
    - expected: 128 on CP/M (= floor(200/128) * 128), 200 on X1
  Test 5: switching file numbers (exercises active-buffer fnum switching)
    - FPUTC to fnum 0, then FPUTC to fnum 1: flushes fnum 0 on switch
    - verifies HL/DE preservation across ACTBUF_FLUSH

  Note: each test closes and reopens between phases (mixing FGETC/FPUTC
  with FREAD/FWRITE/FSEEK on the same open handle is not supported).
*/

VAR I, READ_VAL, READ_COUNT;

MAIN()
{
	/* === Test 1: FPUTC x 200 + flush at close === */
	FOPEN(0, "TEST.DAT", 3);   /* mode 3 = create */
	FOR I=0 TO 199 BEGIN
		FPUTC(0, I & $FF);
	END;
	FCLOSE(0);

	/* === Test 2: FGETC x 200 reads the same values === */
	FOPEN(0, "TEST.DAT", 0);
	FOR I=0 TO 199 BEGIN
		READ_VAL = FGETC(0);
		IF READ_VAL != (I & $FF) THEN BEGIN
			PRINT("FGETC mismatch at ", I, ": got ", READ_VAL, /);
			FCLOSE(0);
			RETURN;
		END;
	END;
	FCLOSE(0);
	PRINT("FGETC/FPUTC OK", /);

	/* === Test 3: FREAD multi-record (256 byte = 2 records) === */
	FOPEN(0, "TEST.DAT", 0);
	READ_COUNT = FREAD(0, $5000, 256);
	PRINT("FREAD(256) returned ", READ_COUNT, /);  /* expected: 256 (CP/M), 200 (X1) */
	FCLOSE(0);

	/* === Test 4: FREAD partial (200B = floor -> 128) === */
	FOPEN(0, "TEST.DAT", 0);
	READ_COUNT = FREAD(0, $5100, 200);
	PRINT("FREAD(200) returned ", READ_COUNT, /);  /* expected: 128 (CP/M), 200 (X1) */
	FCLOSE(0);

	/* === Test 5: switching fnum (the HL/DE keeping path) === */
	FOPEN(0, "AAA.DAT", 3);
	FOPEN(1, "BBB.DAT", 3);
	FPUTC(0, $41);                                /* 'A' to fnum 0 */
	FPUTC(1, $42);                                /* 'B' to fnum 1: at the fnum switch
	                                                  fnum 0's dirty buffer is flushed */
	FCLOSE(0);
	FCLOSE(1);
	/* check: AAA.DAT begins with 'A' */
	FOPEN(0, "AAA.DAT", 0);
	READ_VAL = FGETC(0);
	IF READ_VAL != $41 THEN BEGIN
		PRINT("Test 5 FAIL: AAA.DAT[0]=", READ_VAL, /);
		FCLOSE(0);
		RETURN;
	END;
	FCLOSE(0);
	FOPEN(1, "BBB.DAT", 0);
	READ_VAL = FGETC(1);
	IF READ_VAL != $42 THEN BEGIN
		PRINT("Test 5 FAIL: BBB.DAT[0]=", READ_VAL, /);
		FCLOSE(1);
		RETURN;
	END;
	FCLOSE(1);
	PRINT("Test 5 fnum switch OK", /);
}
