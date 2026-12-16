//! Private headless runner for the 8 MiB DMA + 24 MiB CPU development profile.
use emulator_core::{Bus, Cpu};
use std::io::{Read, Write};
use std::os::fd::FromRawFd;

fn main() {
    let mut bus = Bus::new_without_bios();
    assert_eq!(bus.ram().len(), 32 << 20);
    for bank in 0..16 {
        bus.write32(0x8004_0100 + (bank<<21), bank+1);
    }
    for bank in 0..16 {
        assert_eq!(bus.read32(0xa004_0100 + (bank<<21)), bank+1);
    }
    // A one-entry OTC transfer with bit 23 set must wrap in the low 8 MiB.
    bus.write32(0x1f80_10f0, 0x0f65_4321);
    bus.write32(0x1f80_10e0, 0x00e4_0100);
    bus.write32(0x1f80_10e4, 1);
    bus.write32(0x1f80_10e8, 0x1100_0002);
    bus.add_cycles(1024);
    assert_eq!(bus.read32(0x8064_0100),0x00ff_ffff);
    assert_eq!(bus.read32(0x80e4_0100),8);
    assert_eq!(bus.read32(0x8004_0100),1);
    println!("ENG_BUS banks=16 dma_mib=8 cpu_only_mib=24 otc=ok");
    if std::env::args().nth(1).as_deref()==Some("--test"){return;}
    let mut raw=Vec::new();
    std::io::stdin().read_to_end(&mut raw).unwrap();
    let exe=psx_iso::Exe::parse(&raw).unwrap();
    assert!((exe.load_addr&0x1fff_ffff) as usize + exe.payload.len() < (8<<20));
    let mut bus=Bus::new_without_bios();
    let mut cpu=Cpu::new();
    bus.load_exe_payload(exe.load_addr,&exe.payload);
    cpu.seed_from_exe(exe.initial_pc,exe.initial_gp,exe.initial_sp());
    bus.enable_hle_bios();
    bus.attach_digital_pad_port1();
    let disc = std::env::var("ENG_DISC_FD").ok();
    if let Some(ref descriptor) = disc {
        let fd: i32 = descriptor.parse().unwrap();
        // This descriptor is the private memfd created by the game launcher.
        let mut stream = unsafe { std::fs::File::from_raw_fd(fd) };
        let mut sectors = Vec::new();
        stream.read_to_end(&mut sectors).unwrap();
        assert!(!sectors.is_empty() && sectors.len() % 2352 == 0);
        bus.cdrom.insert_disc(Some(psx_iso::Disc::from_bin(sectors)));
    }
    let clock=std::env::var("ENG_CLOCK").unwrap_or_else(|_|"1".to_string());
    assert!(clock=="1" || clock=="8");
    bus.eng_clock_shift=if clock=="8"{3}else{0};
    cpu.set_block_cache_enabled(clock=="1");
    println!("ENG_CLOCK multiplier={clock}");
    // Parent passes a pipe to FFmpeg. Only scanout is recorded.
    let fd:i32=std::env::var("ENG_FRAME_FD").unwrap().parse().unwrap();
    let mut video=unsafe{std::fs::File::from_raw_fd(fd)};
    let fd:i32=std::env::var("ENG_PCM_FD").unwrap().parse().unwrap();
    let mut audio=unsafe{std::fs::File::from_raw_fd(fd)};
    let mut pixels=vec![0u8;320*240*2];
    let mut frames=0;
    let mut cycles=0u64;
    let mut pairs=0u64;
    let mut until=bus.cycles();
    let end:u32=std::env::var("ENG_TICKS").unwrap().parse().unwrap();
    for frame in 0..(end*3+360) {
        // Do not sample the scheduler's partial-frame wakeups as scanouts.
        let start=bus.cycles();
        // A CPU block or a CD DMA can cross the deadline. Keep scanout on
        // the original grid instead of accumulating that overrun every field.
        until+=bus.vblank_period();
        while bus.cycles()<until {
            cpu.run(&mut bus,2_000_000,until,|_|false).1.unwrap();
        }
        bus.run_spu_to_current_cycle();
        let pcm=bus.spu.drain_audio();
        let tick=bus.read32(0x81ff_fffc);
        if frame%120==0 {println!("ENG_VB {frame} pc={:08x} state={tick} gp0={}",cpu.pc(),bus.gpu.gp0_write_count());}
        if tick==0 {
            assert!(frame<360,"game did not initialize");
            until=bus.cycles();
            continue;
        }
        assert!(bus.cycles()-until<bus.vblank_period(),"skipped scanout");
        if tick>end && frames>0 {
            if disc.is_some() { println!("ENG_CD dropped={}",bus.cdrom_dropped_sectors()); }
            println!("ENG_VIDEO frames={frames} cycles={cycles} pairs={pairs}");
            return;
        }
        // Count exact audio clock edges, including partial cycles carried across fields.
        let period=emulator_core::spu::SAMPLE_CYCLES;
        assert_eq!(pcm.len() as u64, bus.cycles()/period-start/period);
        cycles+=bus.cycles()-start;
        pairs+=pcm.len() as u64;
        let a=bus.gpu.display_area();
        assert_eq!((a.width,a.height),(320,240));
        for y in 0..240 {
            let base=(a.y as usize+y)*1024+a.x as usize;
            let line=&bus.gpu.vram.words()[base..base+320];
            for (p,v) in pixels[y*640..][..640].chunks_exact_mut(2).zip(line){
                p.copy_from_slice(&v.to_le_bytes());
            }
        }
        video.write_all(&pixels).unwrap();
        let mut interleaved=Vec::with_capacity(pcm.len()*4);
        for (l,r) in pcm {
            interleaved.extend_from_slice(&l.to_le_bytes());
            interleaved.extend_from_slice(&r.to_le_bytes());
        }
        audio.write_all(&interleaved).unwrap();
        frames+=1;
    }
    panic!("unfinished tour");
}
