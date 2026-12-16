#if !__cplusplus
using static Engrenagens.Siege;
#endif
namespace Engrenagens {
    // At zero yaw X goes right and Z goes into the scene. Positions
    // use the same 1/64 units as the skinned mesh. One tick is 1/30 second.
    public sealed class Walk {
        public const int LimitX=480*64, LimitZ=560*64, Stride=192, Fade=6;
        public int X, Z, CameraX, CameraZ, Phase, Idle, Speed, Weight;
        public bool Passage, RecordedPassage;
        public int Forward, Back, Left, Right, Index, SumX, SumZ, Moving;
        public int JogWeight, RoadieTicks, RoadieWeight, AimTicks, AimWeight, HudTicks;
        public int Rounds, Gauge, Refill, FireDelay, Flash, RaiseWeight, ActionTicks;
        public bool Shot;
        // 65536 units per revolution. Positive yaw turns right, pitch looks up.
        public int Yaw, Pitch, Facing, ViewSin, ViewCos;
#if __cplusplus
        int HistoryX[Fade], HistoryZ[Fade];
        static int Radius(int x,int y) { return Siege::Radius(x,y); }
        static int Axis(int v,int r,int d) { return Siege::Axis(v,r,d); }
        static int Abs(int v) { return Siege::Abs(v); }
        static int Sin(int v) { return Siege::Sin(v); }
        static int Clamp(int v,int a,int b) { return Siege::Clamp(v,a,b); }
#else
        int[] HistoryX=new int[Fade], HistoryZ=new int[Fade];
#endif
        public static int Wave(int angle) {
            int i=angle>>8;
            return Sin(i)+((Sin(i+1)-Sin(i))*(angle&255)>>8);
        }
        // Bearing in turn units, measured clockwise from camera forward.
        // Approximate atan in one octant and mirror into the other seven.
        public static int Bearing(int x,int z) {
            int ax=Abs(x),az=Abs(z);
            if(ax+az==0)return 0;
            int ratio=ax>az?az*256/ax:ax*256/az;
            int angle=ratio*(8192+((256-ratio)*2848>>8))>>8;
            if(ax>az)angle=16384-angle;
            if(z<0)angle=32768-angle;
            return x<0?-angle:angle;
        }
        public void Begin() {
            Passage=RecordedPassage=false;
            Yaw=Pitch=Facing=ViewSin=0;
            ViewCos=1024;
            X=CameraX=0;
            Z=CameraZ=-200*64;
            Phase=11*256;
            JogWeight=RoadieTicks=RoadieWeight=AimTicks=AimWeight=HudTicks=0;
            Rounds=306; Gauge=66;
            Refill=FireDelay=Flash=RaiseWeight=ActionTicks=0;
            Shot=false;
            Idle=Speed=Weight=Index=SumX=SumZ=Forward=Back=Left=Right=Moving=0;
            for(int i=0;i<Fade;i++) HistoryX[i]=HistoryZ[i]=0;
        }
        public void Tick(int lx,int ly,int rx,int ry,bool cross=false,bool walkOnly=false,bool aim=false,bool fire=false) {
            // All effects are driven by simulation ticks, independent of render FPS.
            if(Refill>0 && --Refill==0)Gauge=Clamp(Rounds,0,66);
            if(Flash>0)Flash--;
            if(FireDelay>0)FireDelay-=2;
            Shot=fire && FireDelay<=0 && Gauge>0 && Rounds>0;
            if(Shot){
                Rounds--; Gauge--;
                FireDelay=5+Clamp(FireDelay,-1,0);
                Flash=2;
                if(Gauge==0 && Rounds>0)Refill=45;
            }else if(!fire && FireDelay<0)FireDelay=0;
            ActionTicks=Shot?10:Clamp(ActionTicks-1,0,10);
            bool raised=aim || ActionTicks>0;
            AimTicks=Clamp(AimTicks+(aim?1:-1),0,Fade);
            AimWeight=AimTicks*256/Fade;
            RaiseWeight=Shot?256:Clamp(RaiseWeight+(raised?43:-43),0,256);
            HudTicks=(raised || fire || Refill>0)?45:Clamp(HudTicks-1,0,45);
            int look=Radius(rx,ry);
            Yaw=(Yaw+10*Axis(rx,look,14))&65535;
            Pitch=Clamp(Pitch+5*Axis(ry,look,14),-5300,2900);
            ViewSin=Wave(Yaw);
            ViewCos=Wave(Yaw+16384);
            int radius=Radius(lx,ly);
            int h=Axis(lx,radius,18), f=Axis(ly,radius,18);
            // Average the input over the transition. Even an instant reversal
            // decelerates through idle before the other foot pushes off.
            if(HistoryX[Index]!=0 || HistoryZ[Index]!=0)Moving--;
            if(h!=0 || f!=0)Moving++;
            SumX+=h-HistoryX[Index]; SumZ+=f-HistoryZ[Index];
            HistoryX[Index]=h; HistoryZ[Index]=f;
            Index=(Index+1)%Fade;
            int x=SumX/Fade, z=SumZ/Fade;
            int wx=x*ViewCos+z*ViewSin, wz=z*ViewCos-x*ViewSin;
            int right=Passage?844*64:LimitX;
            bool wallX=(X>=right && wx>0)||(X<=-LimitX && wx<0);
            bool wallZ=(Z>=LimitZ && wz>0)||(Z<=-LimitZ && wz<0);
            if(wallX)wx=0;
            if(wallZ)wz=0;
            if(wallX || wallZ){
                x=(wx*ViewCos-wz*ViewSin)/1048576;
                z=(wz*ViewCos+wx*ViewSin)/1048576;
            }
            Speed=Clamp(Radius(x,z),0,127);
            // Low stick travel walks. The upper range blends to an upright run.
            // Keep this base gait active under the X override so releasing X
            // returns directly to the gait selected by the stick.
            int jog=(walkOnly || raised)?0:Clamp((radius-80)*8,0,256);
            int ramp=(256+Fade-1)/Fade;
            JogWeight=Speed==0?0:JogWeight+Clamp(jog-JogWeight,-ramp,ramp);
            RoadieTicks=Speed==0?0:Clamp(RoadieTicks+((cross && !raised && radius>18)?1:-1),0,Fade);
            RoadieWeight=RoadieTicks*256/Fade;
            int stride=Stride*(256+JogWeight+((512-JogWeight)*RoadieWeight>>8))>>8;
            int before=X;
            // The second recording traverses the cell along Z and the hall
            // along X. Calibrate travel per axis only for that recorded take.
            int stepX=wx*stride/(127*1024), stepZ=wz*stride/(127*1024);
            X=Clamp(X+(RecordedPassage?stepX*165/100:stepX),-LimitX,right);
            Z=Clamp(Z+(RecordedPassage?stepZ*139/100:stepZ),-LimitZ,LimitZ);
            if(Passage) {
                // The jambs run between X=480 and 512 in the shared frame.
                // Stop on the side we came from when approaching the solid wall.
                if(X>428*64 && X<562*64 && (Z<58*64 || Z>166*64)) {
                    if(before<=428*64) X=428*64;
                    else if(before>=562*64) X=562*64;
                    else Z=Clamp(Z,58*64,166*64);
                }
                if(X>=562*64) Z=Clamp(Z,36*64,188*64);
            }
            // Walk and upright run can strafe. Roadie turns into the movement.
            if(Speed>0 || raised){
                int target=Yaw+(!raised && RoadieWeight>=128?Bearing(x,z):0);
                int turn=(raised || RoadieWeight>0)?5500:2400;
                Facing=(Facing+Clamp(((target-Facing+32768)&65535)-32768,-turn,turn))&65535;
            }
            CameraX+=(X-CameraX)/6;
            CameraZ+=(Z-CameraZ)/6;
            Idle=(Idle+1)%50;
            // A short partial stride for slow input. All four walk cycles
            // share the same foot-contact phase, including through diagonals.
            Weight=Clamp(Speed*4,0,Moving*256/Fade);
            Forward=Back=Left=Right=0;
            if(Speed==0) return;
            int lateral=Weight*Abs(x)/(Abs(x)+Abs(z));
            if(x>0)Right=lateral; else Left=lateral;
            if(z>0)Forward=Weight-lateral; else Back=Weight-lateral;
            // The shared cycle spans 40 walk, 20 upright or 16 roadie frames.
            int cadence=256+JogWeight+((384-JogWeight)*RoadieWeight>>8);
            Phase=(Phase+Speed*256*cadence/(127*Weight))%(40*256);
        }
#if !__cplusplus
        public void Tick(int lx,int ly) { Tick(lx,ly,0,0); }
#endif
    };
}
