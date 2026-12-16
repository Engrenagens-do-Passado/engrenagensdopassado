// Development-only controller and camera test. No campaign state or mission logic.
namespace development {
bool ramReady = false;
bool preview = false;

void loadPreview(psyqo::GPU& gpu) {
    Ps1EmbeddedAsset image{};
    if (!archive.TryFind("preview.bin", image)) return;
    check(image.Length == 320 * 240 * sizeof(uint16_t));
    psyqo::Rect area;
    area.pos={{.x=640,.y=256}};
    area.size={{.w=320,.h=240}};
    gpu.uploadToVRAM(reinterpret_cast<const uint16_t*>(image.Data),area);
    preview=true;
}

void drawPreview() {
    // Two 160-pixel strips. Start the second page at x=768 with a 32px inset.
    for (int i=0; i<2; ++i) {
        int x=i*160, u=i*32;
        quad({x,0,0,u,0}, {x+160,0,0,u+160,0},
             {x,240,0,u,240}, {x+160,240,0,u+160,240},
             0x808080,4,10+2*i,1);
    }
}
unsigned contacts = 0, swaps = 0, sprints = 0, peeks = 0;

// Test for mirrored memory before using the expanded heap. Save and restore all four
// words. The first is our own static word, the rest are in unused development RAM.
alignas(16) volatile uint32_t probe;
bool independentBanks() {
    volatile uint32_t* bank[4];
    uint32_t saved[4];
    const auto base = reinterpret_cast<uintptr_t>(&probe);
    for (unsigned i = 0; i < 4; ++i) {
        bank[i] = reinterpret_cast<volatile uint32_t*>(base + i * 0x200000u);
        saved[i] = *bank[i];
    }
    for (unsigned i = 0; i < 4; ++i) *bank[i] = 0x5ac70000u + i;
    bool ok = true;
    for (unsigned i = 0; i < 4; ++i) {
        if (*bank[i] != 0x5ac70000u + i) ok = false;
    }
    for (unsigned i = 0; i < 4; ++i) *bank[i] = saved[i];
    return ok;
}

void reset() {
    sim.Begin();
    sim.Pz = -1190;
    // Static lanes. Collision and geometry use the same half-extents.
    for (int row=0; row<4; ++row) {
        int z = -860+row*575;
        sim.Block(4*row, row%2 ? 290 : 0, z, 180, 48);
        sim.Block(4*row+1, -790, z+145, 76, 155);
        sim.Block(4*row+2, 890, z-20, 164, 55);
        sim.Block(4*row+3, -305, z+320, 115, 39);
    }
    sim.Camera();
}

#if defined(ENG_MENU)
#include "menu.inc"
#endif

void tick(int buttons, const Sample& sample) {
    int press = buttons & ~sim.Previous;
#if defined(ENG_MENU)
    if (menu::active() || (sim.Mode==Siege::Pause && (press&Siege::Circle))) {
        menu::tick(buttons,press,sample);
        sim.Previous=buttons;
        return;
    }
#endif
    if (preview) {
        sim.Previous=buttons;
        if (press & Siege::Start) preview=false;
        return;
    }
    if (press & Siege::Triangle) reset();
    sim.Previous = buttons;
    if (press & Siege::Start) {
        sim.Mode = sim.Mode==Siege::Pause ? Siege::Battle : Siege::Pause;
        sound(1);
    }
    if (sim.Mode != Siege::Battle) return;
    ++sim.Time;
    int cover = sim.Cover, side = sim.Side, sprint = sim.Sprint;
    bool aiming = sim.Peek;
    sim.Event = 0;
#if defined(ENG_MENU)
    const auto control=menu::controls(sample);
    sim.Move(press,control.lx,control.ly,control.rx,control.ry);
#else
    sim.Move(press, sample.lx, sample.ly, sample.rx, sample.ry);
#endif
    if (cover<0 && sim.Cover>=0) ++contacts;
    if (side!=sim.Side) ++swaps;
    if (!sprint && sim.Sprint) ++sprints;
    if (!aiming && sim.Peek && sim.Cover>=0) ++peeks;
    sound(sim.Event);
}

// Neutral articulated volumes for checking stride, crouching and camera clearance.
void mannequin() {
    if (Siege::Length(cx-sim.Px,cz-sim.Pz)<94) return;
    const int crouch = sim.Cover>=0 && !sim.Peek ? 48 : sim.Sprint ? 24 : 0;
    const int stride = (sim.Vx || sim.Vz) ? sn(sim.Step*2)*23/1024 : 0;
    const int body = 118-crouch+ab(stride)/5;
    const int lean = sim.Peek ? sim.Side*9 : 0;
    const int forward = sim.Sprint ? 18 : 0;
    shell(lean,body,forward,74,79,46,0x77818a,4,-6);
    shell(lean,body+57,forward+7,37,43,40,0x989fa6,4,-8);
    gear(lean,body+25,forward-23,44,6,4,0xf6be61,0,-10);
    for (int sign=-1; sign<=1; sign+=2) {
        const int swing = stride*sign;
        const int raise = swing>0 ? swing/2 : 0;
        shell(lean+sign*39,body+10,forward-swing/2,26,38,30,0x515f6c,4,-8);
        gear(lean+sign*39,body-19,forward+12-swing,18,32,21,0x79868b,4);
        gear(17*sign,body-54,7+swing/2,25,41,29,0x49545d,4);
        gear(17*sign,(body-72+raise)/2,swing,22,body-72-raise,22,0x374049,4);
        gear(17*sign,8+raise,swing+7,23,14,36,0x242932,1);
    }
    box(sim.Px,2,sim.Pz,101,2,70,0x212629,0,sim.Yaw,2);
}

void render() {
#if defined(ENG_MENU)
    if(menu::settings.fps)
#endif
    {
    rect(14,13,134,17,dark);
    label(20,18,"DEV   8 MB",ice);
    number(94,18,(rate10+5)/10,ivory);
    label(112,18,"FPS",ivory);
    }
    const char* help = !analog ? "ATIVE OS DOIS ANALOGICOS" :
        sim.Mode==Siege::Pause ? "PAUSA    /    START" :
        sim.Cover>=0 ? "L2 ESPIAR    /    O SOLTAR" :
        sim.Near(sim.Px,sim.Pz,122)>=0 ? "X    /    COBERTURA" :
        "L3 CORRER    /    R3 OMBRO";
#if defined(ENG_MENU)
    if(sim.Mode==Siege::Pause && analog) help="START  RESUME     O  MAIN MENU";
    if(menu::settings.hints || !analog || sim.Mode==Siege::Pause)
#endif
    {
        rect(63,206,194,17,dark);
        center(211,help,ivory);
    }
    if (sim.Peek) {
        rect(151,106,6,2,ivory); rect(163,106,6,2,ivory);
        rect(159,98,2,5,ivory); rect(159,111,2,5,ivory);
    }
    mannequin();
    for (int i=0; i<Siege::Count; ++i) {
        const int x=sim.Bx[i], z=sim.Bz[i], w=sim.W[i]*2, d=sim.D[i]*2;
        box(x,60,z,w,120,d,0x526371,2);
        box(x,124,z,w+4,8,d+4,sim.Cover==i ? ice : 0xd1a064,0,0,-2);
    }
    for (int z=-1600; z<1600; z+=400) for (int x=-1600; x<1600; x+=400) {
        face(view(x,0,z+400),view(x+400,0,z+400),view(x+400,0,z),view(x,0,z),
             (((x+z)/400)&1) ? 0x65676b : 0x555960,3,128,246);
    }
    for (int i=-3; i<=3; ++i) {
        box(465*i,168,1670,459,336,80,0x414d58,1);
        box(465*i,350,1670,455,25,95,0x79838b,4);
        for (int side=-1; side<=1; side+=2) {
            box(1655*side,133,465*i,84,266,457,0x414d58,1);
        }
    }
    for(int j=0;j<12;j++)rect(0,j*9,320,9,0x57687e + j*0x060504,254);
}
}
