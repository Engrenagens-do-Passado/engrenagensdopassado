//! Private headless runner for the 8 MiB DMA + 24 MiB CPU development profile.
use emulator_core::{Bus, Cpu};
use std::io::Read;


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
    let clock=std::env::var("ENG_CLOCK").unwrap_or_else(|_|"1".to_string());
    assert!(clock=="1" || clock=="8");
    bus.eng_clock_shift=if clock=="8"{3}else{0};
    cpu.set_block_cache_enabled(clock=="1");
    println!("ENG_CLOCK multiplier={clock}");
    let bench=std::env::var_os("ENG_BENCH").is_some();
    let locked=std::env::var_os("ENG_LOCKED").is_some();
    if let Ok(path)=std::env::var("ENG_DISC") {
        assert!(path.strip_prefix("/proc/self/fd/").unwrap().parse::<u32>().is_ok());
        let sectors=std::fs::read(path).unwrap();
        assert_eq!(sectors.len()%2352,0);
        println!("ENG_DISC sectors={} cdrom=attached",sectors.len()/2352);
        bus.cdrom.insert_disc(Some(psx_iso::Disc::from_bin(sectors)));
    }
    let campaign=std::env::var_os("ENG_CAMPAIGN").is_some();
    let mut frames=0;
    let mut started=false;
    let mut audio_hash=2166136261u32;
    let mut samples=0;
    let mut last=0;
    let mut first_cycle=0;
    for frame in 0..if campaign { 16000 } else if bench { 9500 } else { 3600 } {
        let until=bus.cycles()+bus.vblank_period();
        while bus.cycles()<until {
            cpu.run(&mut bus,2_000_000,until,|_|false).1.unwrap();
        }
        bus.run_spu_to_current_cycle();
        let pcm=bus.spu.drain_audio();
        let tick=bus.read32(if campaign {0x81ff_fff8} else {0x81ff_fffc});
        if frame%120==0 {println!("ENG_VB {frame} pc={:08x} state={tick} gp0={}",cpu.pc(),bus.gpu.gp0_write_count());}
        if locked {
            assert_eq!(tick,0,"unlocked without a valid session");
            if frame==180 {
                println!("LOCKED_OK fields=180");
                return;
            }
            continue;
        }
        if bench {
            if tick==0x66554433 {println!("BENCH_DONE cycles={} dropped={}",bus.cycles(),bus.cdrom_dropped_sectors());return;}
            if tick==0xfafafafa {panic!("benchmark reported failure");}
            continue;
        }
        for (l,r) in pcm {
            if l!=0 || r!=0 {started=true;}
            if started && samples<450560 {
                audio_hash=(audio_hash ^ ((l as u16 as u32) | ((r as u16 as u32)<<16))).wrapping_mul(16777619);
                samples+=1;
            }
        }
        if tick==0 {assert!(frame<360,"initialization timeout");continue;}
        if frames==0 {first_cycle=bus.cycles();}
        if !campaign && tick>=601 && frames>0 {
            assert_eq!(samples,450560);
            println!("HALL_DONE frames={} first_cycle={} cycles={} pcm_fnv={:08x} samples={} dropped={}",
                frames,first_cycle,bus.cycles()-first_cycle,audio_hash,samples,bus.cdrom_dropped_sectors()); return;
        }
        let a=bus.gpu.display_area();
        assert_eq!((a.width,a.height),(320,240));
        if last!=tick {
            // Hash all scanlines. Deterministic builds suppress the changing telemetry.
            let mut crc=2166136261u32;
            for y in 0..240 {
                let base=(a.y as usize+y)*1024+a.x as usize;
                for v in &bus.gpu.vram.words()[base..base+320] {
                    crc=(crc ^ *v as u32).wrapping_mul(16777619);
                }
            }
            println!("ENG_CHECK tick={} fnv={:08x}",tick,crc);
            if campaign {
                assert_eq!(tick,last+1,"incomplete campaign scanout");
                if tick==2483 {
                    println!("CAMPAIGN_DONE frames={tick} fields={} dropped={}",frames+1,bus.cdrom_dropped_sectors());
                    return;
                }
            }
            last=tick;
        }
        frames+=1;
    }
    panic!("timeout");
}
