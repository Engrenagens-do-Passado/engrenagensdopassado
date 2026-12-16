#if !__cplusplus
using static Engrenagens.Siege;
#endif
namespace Engrenagens {
    // Positive X is screen right, positive Z goes into the scene. Positions
    // use the same 1/64 units as the skinned mesh. One tick is 1/30 second.
    public sealed class Walk {
        public const int LimitX=480*64, LimitZ=560*64, Stride=192, Fade=6;
        public int X, Z, CameraX, CameraZ, Phase, Idle, Speed, Weight;
        public int Forward, Back, Left, Right, Index, SumX, SumZ, Moving;
#if __cplusplus
        int HistoryX[Fade], HistoryZ[Fade];
        static int Radius(int x,int y) { return Siege::Radius(x,y); }
        static int Axis(int v,int r,int d) { return Siege::Axis(v,r,d); }
        static int Abs(int v) { return Siege::Abs(v); }
        static int Clamp(int v,int a,int b) { return Siege::Clamp(v,a,b); }
#else
        int[] HistoryX=new int[Fade], HistoryZ=new int[Fade];
#endif
        public void Begin() {
            X=CameraX=0;
            Z=CameraZ=-200*64;
            Phase=11*256;
            Idle=Speed=Weight=Index=SumX=SumZ=Forward=Back=Left=Right=Moving=0;
            for(int i=0;i<Fade;i++) HistoryX[i]=HistoryZ[i]=0;
        }
        public void Tick(int lx,int ly) {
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
            if((X>=LimitX && x>0)||(X<=-LimitX && x<0))x=0;
            if((Z>=LimitZ && z>0)||(Z<=-LimitZ && z<0))z=0;
            Speed=Clamp(Radius(x,z),0,127);
            X=Clamp(X+x*Stride/127,-LimitX,LimitX);
            Z=Clamp(Z+z*Stride/127,-LimitZ,LimitZ);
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
    };
}
