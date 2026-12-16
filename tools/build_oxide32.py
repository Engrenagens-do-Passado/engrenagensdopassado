"""Build the private Engrenagens 8+24 MiB development machine, from local source."""
from pathlib import Path
import os
import shutil
import subprocess as sp

REV = '0b031c763d64892e38ff1e44ae32cb66a156cfd6'
SOURCE = Path.home()/'dev/helworks-emu/PSoXide-emulator'
HERE = Path(__file__).resolve().parent
CORE = HERE/('core-'+REV[:12])


def patch():
    # A pinned source export, never the shared checkout or EmuCap binaries.
    if not CORE.exists():
        CORE.mkdir()
        with sp.Popen(['git','-C',SOURCE,'archive',REV],stdout=sp.PIPE) as arc:
            sp.run(['tar','-x','-C',CORE],stdin=arc.stdout,check=True)
            if arc.wait():
                raise RuntimeError('PSoXide archive failed')
    def rewrite(file, edits):
        original = sp.check_output(['git','-C',SOURCE,'show',REV+':'+file]).decode()
        for before,after in edits:
            if before not in original:
                raise RuntimeError('Unexpected core layout '+file)
            original=original.replace(before,after)
        path=CORE/file
        if path.read_text()!=original:
            path.write_text(original)
    rewrite('crates/psx-hw/src/memory.rs', [
        ('pub const SIZE: usize = 2 * 1024 * 1024;', 'pub const SIZE: usize = 32 * 1024 * 1024;'),
        ('pub const MIRROR_END: u32 = 0x0080_0000;', 'pub const MIRROR_END: u32 = SIZE as u32;'),
        ('ram::SIZE as u32 * 4, ram::MIRROR_END','ram::SIZE as u32, ram::MIRROR_END')])
    root='emu/crates/emulator-core/src/'
    # CPU accesses use ram::SIZE. Stream and linked-list DMA, including
    # SPU, GPU, CD and MDEC helpers, have their own 23-bit address mask.
    rewrite(root+'bus.rs', [
        ('0x001f_fffc','0x007f_fffc'),('0x001f_ffff','0x007f_ffff'),
        ('end <= self.ram.len() as u64','end <= 0x0080_0000u64'),
        ('(self.ram.len() - offset) / 4','(0x0080_0000usize - offset) / 4'),
        # The R3000A advances at a multiple of the device clock. Carry the
        # subcycle remainder between instructions. GPU, VBlank and SPU events
        # remain in bus cycles. Leave the original 1x path intact.
        ('    cycles: u64,\n    /// Absolute CPU-cycle edge', '''    cycles: u64,
    #[serde(skip)]
    /// Number of CPU cycle bits accumulated per device cycle.
    pub eng_clock_shift: u32,
    #[serde(skip)]
    eng_remainder: u32,
    /// Absolute CPU-cycle edge'''),
        ('            cycles: 0,\n', '            cycles: 0, eng_clock_shift: 0, eng_remainder: 0,\n'),
        ('    fn advance_cycles(&mut self, n: u32) {', '''    fn advance_cycles(&mut self, n: u32) {
        let n = if self.eng_clock_shift == 0 { n } else {
            let total = n as u64 + self.eng_remainder as u64;
            self.eng_remainder = total as u32 & ((1 << self.eng_clock_shift) - 1);
            (total >> self.eng_clock_shift) as u32
        };
        if n == 0 { return; }'''),
        ('(start_addr & 0x007f_ffff)', '(start_addr & 0x01ff_ffff)'),
        ('(end_addr & 0x007f_ffff)', '(end_addr & 0x01ff_ffff)')])
    rewrite(root+'bus/cc_dma.rs',[('0x001f_fffc','0x007f_fffc')])
    rewrite(root+'dma.rs',[('let mask = ram.len() as u32 - 1;', 'let mask = (ram.len() as u32 - 1) & 0x007f_ffff;')])
    dest=CORE/root/'bin/engrenagens32.rs'
    dest.parent.mkdir(exist_ok=True)
    shutil.copyfile(HERE/dest.name,dest)


if __name__=='__main__':
    patch()
    env = dict(os.environ,PATH=str(Path.home()/'.cargo/bin')+':'+os.environ['PATH'])
    sp.run(['cargo','build','--frozen','--profile','dist','-p','emulator-core','--bin','engrenagens32'],
           cwd=CORE,env=env,check=True)
    shutil.copyfile(CORE/'target/dist/engrenagens32',HERE/'oxide32-next')
    (HERE/'oxide32-next').chmod(0o755)
    (HERE/'oxide32-next').replace(HERE/'oxide32')
