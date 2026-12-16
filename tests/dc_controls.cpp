// Drive the same Core button masks and the same meshes as the SH-4 host.
#include "../native/dc_rules.inc"
#include <cassert>
#include <cstdio>

namespace {
constexpr unsigned A=1, B=2, X=4, Y=8, L=256, R=512, Up=1024, Left=4096, Right=8192, Start=16384;

struct Audit final : IAuthoredFrameSink {
    unsigned peakTriangles=0, peakBytes=0;
    bool present(const GeometryFrame& g, const AuthoredOverlayFrame& ui,
                 const ColorRgba&) noexcept override {
        peakTriangles=std::max(peakTriangles,unsigned(g.triangleCount));
        peakBytes=std::max(peakBytes,renderer_detail::parameterBufferCharge(g,ui));
        return ui.glyphCount>0 && renderer_detail::validOverlayFrame(ui) &&
               renderer_detail::fitsParameterBuffer(g,ui);
    }
} audit;

BastiaoTicks ticks;
DcControls controls;
unsigned sounds=0;
void step(unsigned keys=0,int x=0,int y=0,unsigned micros=33334,bool connected=true) {
    DreamcastGamepad pad{connected,keys,int16_t(x*256),int16_t(-y*255),0,0};
    const auto sample=controls.read(sim,pad);
    ticks.update(sim,micros,connected,sample,[](int cue){
        assert(cue>=1 && cue<=10);
        ++sounds;
    });
    if(sim.Time%10==0 || sim.Mode!=Siege::Battle || sim.Event)
        assert(draw(audit,true,connected)==AuthoredFrameStatus::Ok);
}

int axis(int distance) {
    return ab(distance)<21?0:(distance<0?-127:127);
}

void walk(int x,int z) {
    for(int i=0;i<400;i++) {
        int dx=axis(x-sim.Px),dz=axis(z-sim.Pz);
        if(!dx && !dz) {
            for(int j=0;j<4;j++)step();
            return;
        }
        step(0,dx,dz);
        assert(sim.Mode==Siege::Battle);
    }
    assert(false && "Unreachable relay");
}

unsigned defendInput() {
    int best=5000, target=-1;
    for(int i=0;i<4;i++) {
        int distance=Siege::Length(sim.Ex[i]-sim.Px,sim.Ez[i]-sim.Pz);
        if(sim.Life[i]>0 && distance<best && sim.Clear(sim.Px,sim.Pz,sim.Ex[i],sim.Ez[i],-1)) {
            target=i;
            best=distance;
        }
    }
    if(target<0)return 0;
    int x=sim.Ex[target]-sim.Px,z=sim.Ez[target]-sim.Pz;
    int error=(x*sim.Heading(64)-z*sim.Heading(0))/1024-sim.Shoulder;
    if(x*sim.Heading(0)+z*sim.Heading(64)>0 && ab(error)<66+best/4) return L|R;
    return error>0?Right:Left;
}

void relay(int side) {
    walk(side*1340,0);
    step(Y);
    assert(sim.Lock==1980);
    while(sim.Lock) {
        step(defendInput());
        assert(sim.Mode==Siege::Battle);
    }
    assert(sim.Beat==2 && sim.Downs>=4);
    for(int i=0;i<100 && ab((sim.Yaw+128)%256-128)>1;i++)step(sim.Yaw<128?Left:Right);
    step();
}
}

int main(int argc,char** argv) {
    static Bundle data{};
    assert(argc==2);
    auto* file=std::fopen(argv[1],"rb");
    assert(file && std::fread(&data,sizeof(data),1,file)==1 && std::fgetc(file)==EOF);
    std::fclose(file);
    assert(!authorized(data));
    data.magic=0x32574f47;
    data.size=2048;
    data.reserved[0]=data.reserved[1]=0;
    assert(!authorized(data));
    for(auto& p:data.cover)p=1057;
    assert(authorized(data));
    data.cover[1023]=0;
    assert(!authorized(data));

    SpriteTexture texture{data.atlas+16,128,128,128};
    prepareScene(data.parts,texture);
    assert(draw(audit,false,false)==AuthoredFrameStatus::Ok && !frame.summary().triangleCount);
    assert(draw(audit,true,true)==AuthoredFrameStatus::Ok && frame.summary().triangleCount>0);
    step(Start,0,0,12000);
    step(0,0,0,22000);
    assert(sim.Mode==Siege::Battle);
    step(0,0,0,100000);
    assert(sim.Time==3);
    step(0,0,0,33334,false);
    step(Start);
    assert(sim.Mode==Siege::Pause && sim.Time==3);
    step();
    step(Start);
    for(int i=0;i<19;i++)step(0,0,127);
    step(A);
    assert(sim.Cover==8);
    step(X|L|R,70,75);
    assert(sim.Peek && sim.Flash && sim.Pitch>0 && sim.Turn>0);
    step(B);
    assert(sim.Side==1 && sim.Cover<0 && sim.Pitch==0);
    step(X);
    step();
    assert(sim.Side==-1);
    step(A,0,127);
    assert(sim.Cover==8 && sounds);
    while(sim.Mode==Siege::Battle)step();
    assert(sim.Mode==Siege::Lost);
    step(Start);
    step(A,0,127);
    assert(sim.Sprint);
    while(sim.Mode==Siege::Battle)step();
    for(int side:{-1,1}) {
        step(A);
        assert(sim.Mode==Siege::Battle && !sim.Flags && !sim.Time);
        walk(side*1340,-1350);
        relay(side);
        walk(side*1340,-865);
        walk(-side*1340,-865);
        relay(-side);
        walk(-side*1340,1340);
        walk(0,1340);
        step(Y);
        assert(sim.Mode==Siege::Won);
        std::printf("DC_ROUTE_PASS first=%c ticks=%d hp=%d\n",side<0?'A':'B',sim.Time,sim.Health);
    }
    std::printf("DC_FRAME_PASS triangles=%u parameter_bytes=%u\n",audit.peakTriangles,audit.peakBytes);
}
