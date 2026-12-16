#if !__cplusplus
using static Engrenagens.Siege;
#endif
namespace Engrenagens {
    // At zero yaw X goes right and Z goes into the scene. Positions
    // use the same 1/64 units as the skinned mesh. One tick is 1/30 second.
    public sealed class Walk {
        public const int LimitX=480*64, LimitZ=560*64, Stride=192, Fade=6;
        public int X, Z, CameraX, CameraZ, Phase, Idle, Speed, Weight;
        public int Forward, Back, Left, Right, Index, SumX, SumZ, Moving;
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
        public void Begin() {
            Yaw=Pitch=Facing=ViewSin=0;
            ViewCos=1024;
            X=CameraX=0;
            Z=CameraZ=-200*64;
            Phase=11*256;
            Idle=Speed=Weight=Index=SumX=SumZ=Forward=Back=Left=Right=Moving=0;
            for(int i=0;i<Fade;i++) HistoryX[i]=HistoryZ[i]=0;
        }
        public void Tick(int lx,int ly,int rx,int ry) {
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
            bool wallX=(X>=LimitX && wx>0)||(X<=-LimitX && wx<0);
            bool wallZ=(Z>=LimitZ && wz>0)||(Z<=-LimitZ && wz<0);
            if(wallX)wx=0;
            if(wallZ)wz=0;
            if(wallX || wallZ){
                x=(wx*ViewCos-wz*ViewSin)/1048576;
                z=(wz*ViewCos+wx*ViewSin)/1048576;
            }
            Speed=Clamp(Radius(x,z),0,127);
            X=Clamp(X+wx*Stride/(127*1024),-LimitX,LimitX);
            Z=Clamp(Z+wz*Stride/(127*1024),-LimitZ,LimitZ);
            // Orbit freely at rest. On movement take the shortest turn.
            if(Speed>0)Facing=(Facing+Clamp(((Yaw-Facing+32768)&65535)-32768,-2400,2400))&65535;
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
            Phase=(Phase+Speed*256*256/(127*Weight))%(40*256);
        }
#if !__cplusplus
        public void Tick(int lx,int ly) { Tick(lx,ly,0,0); }
#endif
    };
}
