/* Development kit layout. Keep the SDK's stack and gp invariants. */
__stack_start = __ram_top - 64K;
ASSERT(__ram_top == 0x80800000, "Development target requires 8 MiB")
ASSERT(__heap_start <= __stack_start, "Static image overlaps stack")
ASSERT(__sp >= __stack_start && __sp < __ram_top, "Invalid development stack")
_gp = __data_start + 0x7ff0;
ASSERT(__data_end - __data_start <= 0xfff0, "Data exceeds gp-relative range")
