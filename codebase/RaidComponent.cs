using helengine;

namespace Engrenagens {
    /// <summary>Drives the editor scene with the same 30 Hz rules used by the native PS1 host.</summary>
    public sealed class RaidComponent : UpdateComponent {
        readonly Siege Game = new Siege();
        float Accumulated;
        int Pending;
        bool Ready;
        bool Cube;
        bool Unlocked;
        RuntimeTexture Plaque;
        /// <summary>The locked scene carries only a placeholder. The launcher supplies luminance in memory.</summary>
        public string SessionTile { get; set; } = "";

        /// <summary>Release the single dynamic texture when the scene leaves the renderer.</summary>
        public override void ComponentRemoved(Entity entity) {
            if(Plaque!=null) {
                OwnerCore.RenderManager2D.ReleaseTexture(Plaque);
                Plaque=null;
            }
            base.ComponentRemoved(entity);
        }

        /// <summary>Place a part relative to the soldier, with forward along local negative Z.</summary>
        void Mount(int i,int x,int y,int z,float4 rotation) {
            int s=Game.Heading(0), c=Game.Heading(64);
            var part=Parent.Children[i];
            part.LocalPosition=new float3((Game.Px+(x*c+z*s)/1024)*.01f,y*.01f,-(Game.Pz+(z*c-x*s)/1024)*.01f);
            part.LocalOrientation=rotation;
        }

        /// <summary>Sample pad edges before stepping, then publish world transforms once per frame.</summary>
        public override void Update() {
            if(!Ready){
                Game.Begin(); Game.Mode=Siege.Title; Game.Attempts=0; Ready=true;
                Cube=OwnerCore.PlatformInfo.Name=="gamecube";
                // The Dreamcast session is validated by the native host. The
                // editor scene alone never has its in-memory launch data.
                if(Cube) Plaque=GameCubeView.Open(Parent,OwnerCore.RenderManager2D,SessionTile);
                Unlocked=OwnerCore.PlatformInfo.Name!="dc" && (!Cube || Plaque!=null);
            }
            if(!Unlocked) return;
            InputGamepadState state=OwnerCore.Input.GetGamepadState(0);
            int pad=Cube?GameCubePad.Actions(state):(int)state.Buttons;
            if(!state.Connected){
                if(Game.Mode==Siege.Battle) Game.Mode=Siege.Pause;
                Pending=0;
                if(!Cube) return;
            }
            if(state.Connected) {
                Pending|=pad;
                Accumulated+=OwnerCore.DeltaTime;
            }
            while(Accumulated>=1f/30f) {
                if(Cube) {
                    Game.Tick(Pending|pad,GameCubePad.Axis(state.LeftStickX,80),GameCubePad.Axis(-state.LeftStickY,80),
                        GameCubePad.Axis(state.RightStickX,70),GameCubePad.Axis(state.RightStickY,70));
                    if(Game.Event>0) GameCubeView.Sound(Parent,Game.Event);
                } else {
                    Game.Tick(Pending|pad,state.LeftStickX/256,-state.LeftStickY/256,
                        state.RightStickX/256,-state.RightStickY/256);
                }
                Pending=0;
                Accumulated-=1f/30f;
            }
            var nodes=Parent.Children;
            if(Cube) GameCubeView.Draw(Parent,Game,state.Connected);
            float angle=-Game.Turn*.0000958738f;
            float4.CreateFromYawPitchRoll(angle,-.17f+Game.Pitch/4096f,0f,out float4 look);
            float4.CreateFromYawPitchRoll(angle,0f,0f,out float4 facing);
            nodes[0].LocalOrientation=look;
            nodes[0].LocalPosition=new float3(Game.CamX*.01f,Game.EyeHeight()*.01f,-Game.CamZ*.01f);
            int y=Game.Cover>=0&&!Game.Peek?70:(Game.Sprint>0?87:116);
            Mount(1,0,y,0,facing);
            Mount(2,0,y+54,6,facing);
            Mount(3,0,y+34,0,facing);
            Mount(4,0,y,-29,facing);
            Mount(5,0,y+8,-43,facing);
            for(int j=0;j<2;j++){
                int sign=j*2-1;
                int swing=sign*Siege.Sin(Game.Step*2)/50;
                Mount(6+3*j,sign*44,y+9,swing/3,facing);
                Mount(7+3*j,sign*19,48,swing,facing);
                Mount(8+3*j,sign*19,17,swing,facing);
            }
            Mount(12,Game.Side*61,y,53,facing);
            Mount(13,Game.Side*61,y,115,facing);
            nodes[13].Enabled=Game.Flash>0;
            Mount(48,0,2,0,facing);
            for(int i=0;i<8;i++){
                nodes[14+i].LocalPosition=new float3(Game.Bx[i]*.01f,.68f,-Game.Bz[i]*.01f);
                nodes[49+i].LocalPosition=new float3(Game.Bx[i]*.01f,1.39f,-Game.Bz[i]*.01f);
            }
            nodes[29].LocalPosition=new float3(0,2.1f+Game.Drain*.04f,-15.7f);
            nodes[57].LocalPosition=new float3(0,1.39f,10.4f);
            nodes[58].LocalPosition=new float3(0,1.39f,-10.3f);
            for(int i=0;i<4;i++){
                int k=30+4*i;
                for(int j=0;j<3;j++){
                    nodes[k+j].Enabled=Game.Life[i]>0;
                    nodes[k+j].LocalPosition=new float3(Game.Ex[i]*.01f,j==0?.98f:(j==1?1.39f:.32f),-Game.Ez[i]*.01f);
                }
                nodes[k+3].Enabled=Game.Flight[i]>0;
                nodes[k+3].LocalPosition=new float3(Game.Ax[i]*.01f,1.21f,-Game.Az[i]*.01f);
            }
        }
    }
}
