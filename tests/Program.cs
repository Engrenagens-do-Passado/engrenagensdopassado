using Engrenagens;
using static Engrenagens.Siege;
void Check(bool pass,string name){if(!pass) throw new Exception(name);}
string PanelLine(int row,int value) => new string(Enumerable.Range(0,CampaignPanel.Columns)
    .Select(column=>(char)CampaignPanel.Glyph(row,column,value)).ToArray()).Trim();
Check(CampaignOpening.MovieRate==24 && CampaignOpening.StudioCount==2 &&
      CampaignOpening.StudioFrames(0)==143 && CampaignOpening.StudioFrames(1)==212 &&
      CampaignOpening.StudioFrames(2)==0,"studio films before the prison opening");
Check(PanelLine(0,-1)=="--" && PanelLine(0,193)=="19.3","measured FPS");
Check(PanelLine(1,3280)=="3280 KIB","resident memory");
Check(PanelLine(2,1082)=="1082" && PanelLine(3,0)=="0","frame counts");
Check(PanelLine(4,3)=="0.3 MS" && PanelLine(4,514)=="51.4 MS","draw time");
Siege s=new();
s.Tick(Start);
s.Tick(0);
for(int i=0;i<19;i++)s.Tick(0,0,127);
s.Tick(X);
Check(s.Cover==8,"barricada");
s.Tick(L2|R2,-127,0,127,0);
Check(s.Cover==8 && s.Peek && s.Flash>0 && s.Yaw==2 && s.Vx<0,"pad");
s.Tick(Circle);
Check(s.Cover<0,"soltar");
s.Time=96;s.Tick(Start);int t=s.Time;
for(int i=0;i<120;i++)s.Tick(X,0,127,127,127);
Check(s.Time==t && s.Mode==Pause,"pausa");
s.Tick(Start);s.Tick(0);
Check(s.Time==t+1,"retomar");
for(int i=0;i<3;i++){
    s.Time=Limit-1;s.Tick(0);Check(s.Mode==Lost,"perder");
    s.Tick(X);Check(s.Time==0 && s.Health==100 && s.Heat==0 && s.Flags==0 && s.Cover<0 && s.Attempts==i+2 && s.Flight[0]==0 && s.Wave==0,"reinicio");
}
Console.WriteLine("OK pad, pausa no aviso, derrota e 3 reinicios");
for(int i=0;i<8;i++)for(int dir=0;dir<4;dir++)for(int release=0;release<=32;release++){
    s.Begin();s.Life[0]=s.Life[1]=0;s.Time=118;s.Wheel();
    s.Px=s.Bx[i]+Sin(dir*64)*143/1024;s.Pz=s.Bz[i]+Sin(dir*64+64)*143/1024;
    s.Stick(i);
    for(int k=0;k<39;k++){
        s.Tick(k==release?Circle:0);
        Check(s.Near(s.Px,s.Pz,37)<0,"prensado");
        Check(k>=release?s.Cover==-1:s.Cover==i,$"carona {i} {dir} {release} {k}");
        if(k<release)Check(Abs(s.Px-s.Bx[i])+Abs(s.Pz-s.Bz[i])==143,"desvio");
    }
}
Console.WriteLine("OK 1056 saidas dos dentes");
s.Begin();s.Px=-1500;s.Pz=-1430;
for(int j=0;j<300;j++){
    s.Tick(j%17==0?R3:0,0,0,127,j%2==0?45:-45);
    Check(Abs(s.CamX)<=1570 && Abs(s.CamZ)<=1570 && s.Near(s.CamX,s.CamZ,16)<0,"camera");
}
Console.WriteLine("OK camera e troca de ombro");
foreach(int side in new[]{-1,1}){
    s.Begin();s.Tick(0);
    s.Px=side*1310;s.Pz=0;s.Tick(Triangle);
    Check(s.Flags==(side<0?1:2),"flanco");
    s.Tick(0);s.Px=-s.Px;s.Tick(Triangle);Check(s.Flags!=3,"bloqueio de fase");
    while(s.Lock>0){s.Life[0]=s.Life[1]=s.Life[2]=s.Life[3]=0;s.Tick(0);}
    s.Tick(Triangle);
    Check(s.Flags==3,"duas chaves");
    while(s.Lock>0){s.Life[0]=s.Life[1]=s.Life[2]=s.Life[3]=0;s.Tick(0);}
    s.Px=0;s.Pz=1390;s.Tick(0);s.Tick(Triangle);
    Check(s.Mode==Battle,"portao em movimento");
    for(int j=0;j<90;j++)s.Tick(0);
    s.Tick(Triangle);Check(s.Mode==Won,"extracao");
}
Console.WriteLine("OK objetivos em ambas as ordens (posicionamento direto)");
var r=new Random(786);
for(int j=0;j<50000;j++){
    if(s.Mode!=Battle)s.Begin();
    s.Tick(r.Next(1024),r.Next(-128,128),r.Next(-127,129),r.Next(-128,128),r.Next(-127,129));
    Check(s.Near(s.Px,s.Pz,37)<0,"colisao "+j);
}
Console.WriteLine("OK 50000 entradas aleatorias");
foreach(int side in new[]{-1,1}){
    s=new Siege();s.Tick(Start);
    void Go(int x,int z){
        for(int i=0;i<400;i++){
            int dx=x-s.Px,dz=z-s.Pz;
            if(Abs(dx)<21 && Abs(dz)<21){ for(int k=0;k<4;k++)s.Tick(0);return;}
            int hx=Abs(dx)>=21?(dx<0?-127:127):0;
            int hy=Abs(dz)>=21?(dz<0?-127:127):0;
            s.Tick(0,hx,hy);
            Check(s.Mode==Battle,$"perdeu em {s.Px} {s.Pz}");
        }
        throw new Exception($"preso em {s.Px} {s.Pz} ate {x} {z}");
    }
    void Defend(){
        Check(s.Lock>0,"ativar lacre");
        while(s.Lock>0){
            int a=-1,near=5000;
            for(int i=0;i<4;i++){
                int range=Length(s.Ex[i]-s.Px,s.Ez[i]-s.Pz);
                if(s.Life[i]>0 && range<near && s.Clear(s.Px,s.Pz,s.Ex[i],s.Ez[i],-1)){a=i;near=range;}
            }
            int turn=0;
            if(a>=0){
                int x=s.Ex[a]-s.Px,z=s.Ez[a]-s.Pz;
                int error=(x*Sin(s.Yaw+64)-z*Sin(s.Yaw))/1024-s.Shoulder;
                int dot=x*Sin(s.Yaw)+z*Sin(s.Yaw+64);
                turn=error>0?127:-127;
                if(dot>0 && Abs(error)<66+near/4)turn=256;
            }
            if(turn==256)s.Tick(L2|R2);else s.Tick(0,0,0,turn);
            Check(s.Mode==Battle,$"derrota no lacre {s.Sector} {s.Lock} {s.Px} {s.Pz} frags={s.Frags}");
        }
        Check(s.Downs>=4,"ondas");
        for(int j=0;j<90 && Abs((s.Yaw+128)%256-128)>1;j++)s.Tick(0,0,0,s.Yaw<128?-85:85);
        s.Tick(0);
    }
    Go(side*1340,-1350);Go(side*1340,0);s.Tick(Triangle);Defend();
    Go(side*1340,-865);Go(-side*1340,-865);Go(-side*1340,0);s.Tick(Triangle);Defend();
    Go(-side*1340,1340);Go(0,1340);s.Tick(Triangle);
    Check(s.Mode==Won,"vitoria so com controle");
    Console.WriteLine($"OK rota analogica {side} / {s.Time} ticks / HP {s.Health}");
}
s=new Siege(); s.Tick(Start);
s.Life[1]=0;s.Spawn(0,76,-1100);
for(int i=0;i<55;i++)s.Tick(R2|L2);
Check(s.Hot && s.Life[0]==0,"calor e alvo");
for(int i=0;i<24;i++)s.Tick(0,0,127);
s.Tick(X);Check(s.Cover==8,"abrigo apos fogo");
for(int i=0;i<20;i++)s.Tick(0);
Check(s.Heat==0 && !s.Hot,"resfriamento");
Console.WriteLine("OK mira assistida, sobrecarga e resfriamento");
s=new Siege();s.Tick(Start);
for(int i=0;i<90;i++)s.Tick(0,10,-11,-9,9);
Check(s.Px==0 && s.Pz==-1350 && s.Turn==0 && s.Pitch==0,"zona morta");
s.Tick(0,0,0,35,38);
Check(s.Turn>0 && s.Turn<256 && s.Pitch>0 && s.Px==0 && s.Pz==-1350,"ajuste fino");
s.Begin();
for(int j=0;j<9;j++)s.Tick(0,64,0);
int slow=s.Px;
s.Begin();for(int j=0;j<9;j++)s.Tick(0,127,0);
Check(slow>10 && slow<s.Px && s.Yaw==0,"passos graduais");
s.Begin();for(int j=0;j<9;j++)s.Tick(0,127,127);
Check(s.Pz>-1350 && s.Px>0 && Radius(s.Vx,s.Vz)<=13,"diagonal");
s.Begin();s.Tick(L3,0,127);Check(s.Sprint>0,"corrida L3");
s.Tick(L2|R2|R3,62,92,60,-70);
Check(s.Sprint==0 && s.Peek && s.Flash==3 && s.Side<0 && s.Turn>0 && s.Pitch<0,"quatro eixos e gatilhos");
s.Tick(L1);Check(s.Pitch==0,"nivelar");
s.Begin();s.Life[1]=0;s.Spawn(0,84,-1100);
for(int j=0;j<24;j++)s.Tick(L2,0,0,0,127);
Check(s.Pitch==1240 && s.Target<0,"mira acima");
s.Tick(L1|L2);Check(s.Target==0,"mira no alvo");
for(int j=0;j<60;j++)s.Tick(0,0,0,0,-127);
Check(s.Pitch==-1610,"limite inferior");
Console.WriteLine("OK zona morta, velocidade, diagonal, quatro eixos, ajuste fino, L3, R3 e mira vertical");

Walk w=new();
w.Begin();
for(int j=0;j<200;j++)w.Tick(-10,14);
Check(w.X==0 && w.Z==-200*64 && w.Weight==0,"repouso sem deriva");
for(int j=0;j<Walk.Fade;j++){
    int before=w.Weight;
    w.Tick(0,127);
    Check(w.Weight>before && w.Forward==w.Weight,"entrada progressiva");
}
Check(w.Weight==256 && w.Speed==127,"frente");
int startPhase=w.Phase, origin=w.Z;
for(int j=0;j<20;j++)w.Tick(0,127);
Check(w.Z-origin==20*2*Walk.Stride && w.Phase==startPhase && w.JogWeight==256,"corrida normal de 20 quadros");
for(int j=0;j<Walk.Fade;j++){
    int before=w.Weight;
    w.Tick(0,0);
    Check(w.Weight<before,"saida progressiva");
}
int stopped=w.Z;
for(int j=0;j<100;j++)w.Tick(0,0);
Check(w.Z==stopped && w.Speed==0 && w.Weight==0,"parada");
w.Begin();
for(int j=0;j<30;j++)w.Tick(-127,127);
Check(w.X<0 && w.X==-(w.Z+200*64) && w.Left==128 && w.Forward==128,"diagonal");
Check(w.Speed>=125 && w.Speed<=127 && w.Phase<40*256,"limite diagonal");
w.Begin();
for(int j=0;j<30;j++)w.Tick(0,-64);
Check(w.Speed==53 && w.Back==212 && w.Back==w.Weight && w.Z<-200*64,"meio curso");
w.Begin();
for(int j=0;j<300;j++)w.Tick(127,0);
Check(w.X==Walk.LimitX && w.Weight==0,"sem andar contra o limite");
for(int j=0;j<25;j++)w.Tick(127,-127);
Check(w.X==Walk.LimitX && w.Z<-200*64 && w.Back>0 && w.Right==0,"deslizar no limite");
w.Begin();
for(int j=0;j<Walk.Fade;j++)w.Tick(-127,0);
for(int j=0;j<Walk.Fade/2;j++)w.Tick(127,0);
Check(w.Weight==0,"reversao passando pelo neutro");
for(int j=0;j<Walk.Fade/2;j++)w.Tick(127,0);
Check(w.Right==256 && w.Left==0,"reversao completa");
Random movement=new(242);
for(int j=0;j<20000;j++){
    w.Tick(movement.Next(-128,128),movement.Next(-127,129));
    Check(Abs(w.X)<=Walk.LimitX && Abs(w.Z)<=Walk.LimitZ,"limites");
    Check(w.Weight>=0 && w.Weight<=256 && w.Weight==w.Forward+w.Back+w.Left+w.Right,"pesos");
    Check(w.Idle>=0 && w.Idle<50 && w.Phase>=0 && w.Phase<40*256,"quadros");
}
Console.WriteLine("OK locomocao, transicoes, parada, limites e 20000 amostras de controle");
w.Begin();
for(int i=0;i<90;i++)w.Tick(0,0,-9,9);
Check(w.Yaw==0 && w.Pitch==0 && w.X==0 && w.Z==-200*64,"repouso dos dois analogicos");
for(int i=0;i<13;i++)w.Tick(0,0,127,0);
Check(Abs(w.Yaw-16384)<160 && w.Facing==0 && w.Speed==0,"orbita independente");
for(int i=0;i<30;i++)w.Tick(0,127,0,0);
// The turn stops 126 turn units past 90 degrees. Check angular error, since
// a full-speed run now covers twice the distance of the previous walk test.
Check(w.X>9000 && Abs(w.Z+200*64)*64<w.X && w.Facing==w.Yaw,"frente relativa a camera");
for(int i=0;i<60;i++)w.Tick(0,0,0,127);
Check(w.Pitch==2900,"limite para cima");
for(int i=0;i<60;i++)w.Tick(0,0,0,-127);
Check(w.Pitch==-5300,"limite para baixo");
w.Begin();
for(int i=0;i<3000;i++){
    w.Tick(72,97,-107,(i%100<50)?-49:49);
    Check(w.Yaw>=0 && w.Yaw<65536 && w.Facing>=0 && w.Facing<65536,"volta completa");
    Check(w.Pitch>=-5300 && w.Pitch<=2900 && Abs(w.X)<=Walk.LimitX && Abs(w.Z)<=Walk.LimitZ,"giro em movimento");
}
Console.WriteLine("OK orbita, inclinacao, movimento relativo e dois analogicos simultaneos");
w.Begin();
for(int i=0;i<12;i++)w.Tick(0,0,0,0,true);
Check(w.RoadieWeight==0 && w.JogWeight==0 && w.Speed==0 && w.Z==-200*64,"X parado");
for(int i=0;i<12;i++)w.Tick(0,72);
Check(w.JogWeight==0 && w.RoadieWeight==0 && w.Speed>0,"inclinacao parcial anda");
for(int i=0;i<12;i++)w.Tick(0,96);
Check(w.JogWeight==128,"transicao pelo analogico");
for(int i=0;i<12;i++)w.Tick(0,127,0,0,false,true);
int walkFrom=w.Z, walkFoot=w.Phase;
for(int i=0;i<40;i++)w.Tick(0,127,0,0,false,true);
Check(w.Z-walkFrom==40*Walk.Stride && w.Phase==walkFoot && w.JogWeight==0,"caminhada de 40 quadros com L1");
for(int i=0;i<12;i++)w.Tick(0,127);
Check(w.JogWeight==256 && w.RoadieWeight==0,"corrida em pe sem X");
for(int i=0;i<Walk.Fade;i++){
    int old=w.RoadieWeight;
    w.Tick(0,127,0,0,true);
    Check(w.RoadieWeight>old,"entrada da corrida abaixada");
}
int runStart=w.Z, foot=w.Phase;
for(int i=0;i<16;i++)w.Tick(0,127,0,0,true);
Check(w.RoadieWeight==256 && w.Z-runStart==16*3*Walk.Stride && w.Phase==foot,"ciclo da corrida abaixada");
for(int i=0;i<Walk.Fade;i++){
    int old=w.RoadieWeight;
    w.Tick(0,127,0,0,false);
    Check(w.RoadieWeight<old,"soltar X volta a correr em pe");
}
runStart=w.Z;
w.Tick(0,127);
Check(w.RoadieWeight==0 && w.JogWeight==256 && w.Z-runStart==2*Walk.Stride,"velocidade normal");
for(int i=0;i<16;i++)w.Tick(-127,127,0,0,true);
Check(w.Facing==57344 && w.RoadieWeight==256,"corrida diagonal");
for(int i=0;i<16;i++)w.Tick(0,-127,0,0,true);
Check(w.Facing==32768 && w.Back==256,"virar para correr para tras");
for(int i=0;i<16;i++)w.Tick(0,0,0,0,true);
Check(w.RoadieWeight==0 && w.Weight==0,"parar mantendo X");
for(int i=0;i<300;i++)w.Tick(127,0,0,0,true);
Check(w.X==Walk.LimitX && w.RoadieWeight==0 && w.JogWeight==0,"corrida contra o limite");
w.Begin();
for(int i=0;i<24;i++)w.Tick(0,127,70,30,true);
Check(w.RoadieWeight==256 && w.Facing==w.Yaw && w.X>0 && w.Pitch>0,"correr movendo a camera");
w.Begin();
Check(w.RoadieWeight==0 && w.RoadieTicks==0 && w.JogWeight==0,"reinicio durante corrida");
for(int i=0;i<16;i++)w.Tick(-127,0);
Check(w.Left==256 && w.JogWeight==256 && w.Facing==w.Yaw,"corrida lateral em pe");
for(int i=0;i<16;i++)w.Tick(0,-127);
Check(w.Back==256 && w.JogWeight==256 && w.Facing==w.Yaw,"recuo em pe");
Console.WriteLine("OK caminhada, corrida normal nas quatro direcoes e Roadie Run com X");
w.Begin();
for(int i=0;i<22;i++)w.Tick(0,0,127,0);
for(int i=0;i<Walk.Fade;i++){
    int before=w.AimWeight;
    w.Tick(0,0,0,0,aim:true);
    Check(w.AimWeight>before && w.Speed==0,"entrada de L2 parado");
}
Check(w.AimWeight==256 && w.Facing==w.Yaw && w.Weight==0,"L2 alinha apos orbita em repouso");
int aimYaw=w.Yaw;
for(int i=0;i<10;i++)w.Tick(127,0,64,28,aim:true);
Check(w.Yaw!=aimYaw && w.Pitch>0 && w.Facing==w.Yaw && w.Right==256,"L2 e dois analogicos");
Check(w.JogWeight==0 && w.RoadieWeight==0,"L2 anda de lado");
for(int i=0;i<Walk.Fade;i++)w.Tick(0,127,0,0,true);
Check(w.AimWeight==0 && w.RoadieWeight==256,"soltar L2 com X");
for(int i=0;i<Walk.Fade;i++)w.Tick(0,127,0,0,true,false,true);
Check(w.AimWeight==256 && w.JogWeight==0 && w.RoadieWeight==0,"L2 interrompe corrida com X");
for(int i=0;i<Walk.Fade;i++)w.Tick(0,127);
Check(w.AimWeight==0 && w.JogWeight==256,"soltar L2 volta a corrida em pe");
w.Tick(0,0,0,0,aim:true);
w.Tick(0,0);
Check(w.AimWeight==0 && w.HudTicks==44,"toque rapido em L2 mostra o painel da Lancer");
for(int i=0;i<44;i++)w.Tick(0,0);
Check(w.HudTicks==0,"a interface some depois de soltar L2");
w.Tick(0,0,0,0,aim:true);
w.Begin();
Check(w.AimTicks==0 && w.AimWeight==0 && w.HudTicks==0,"reinicio durante a mira");
Console.WriteLine("OK L2, orbita parada, caminhada lateral, prioridade e transicoes com X");
w.Begin();
w.Tick(0,0,0,0,fire:true);
Check(w.Shot && w.Rounds==305 && w.Flash>0 && w.AimWeight==0 && w.RaiseWeight==256,"R2 sem L2");
w.Tick(0,0);
w.Tick(0,0,0,0,fire:true);
Check(!w.Shot && w.Rounds==305,"toque rapido respeita intervalo de R2");
for(int i=0;i<20;i++)w.Tick(0,0);
Check(!w.Shot && w.Flash==0 && w.Rounds==305 && w.RaiseWeight==0,"soltar R2");
w.Begin();
for(int i=0;i<30;i++)w.Tick(0,127,48,10,aim:true,fire:true);
Check(w.AimWeight==256 && w.Speed>0 && w.Rounds==294 && w.Gauge==54,"segurar L2 e R2 em movimento");
for(int i=0;i<180 && w.Gauge>0;i++)w.Tick(0,0,0,0,fire:true);
Check(w.Refill==45 && w.Rounds==240,"pausa ao esvaziar a barra");
for(int i=0;i<44;i++)w.Tick(0,0,0,0,fire:true);
Check(w.Rounds==240 && !w.Shot,"nao gastar durante a pausa");
w.Tick(0,0,0,0,fire:true);
Check(w.Shot && w.Gauge==65 && w.Rounds==239,"retomar com R2 ainda pressionado");
for(int i=0;i<1100;i++)w.Tick(0,0,0,0,fire:true);
Check(w.Rounds==0 && w.Gauge==0 && !w.Shot && w.Refill==0,"parar em zero");
w.Begin();
Check(w.Rounds==306 && w.Gauge==66 && !w.Shot && w.HudTicks==0,"reiniciar depois de R2");
Console.WriteLine("OK R2 com e sem L2, toque, repeticao, pausa, limite e reinicio");

w.Begin();
w.Passage=true;
w.Z=0;
for(int i=0;i<140;i++)w.Tick(127,0);
Check(w.X==428*64,"parede antes da passagem");
w.Z=112*64;
for(int i=0;i<90;i++)w.Tick(127,0);
Check(w.X==844*64,"entrada na segunda sala");
for(int i=0;i<50;i++)w.Tick(0,-127);
Check(w.Z==36*64,"parede lateral da segunda sala");
for(int i=0;i<95;i++)w.Tick(-127,0);
Check(w.X==562*64,"batente no retorno");
w.Z=112*64;
for(int i=0;i<70;i++)w.Tick(-127,0);
Check(w.X<428*64,"volta pela porta");
w.Begin();
Check(!w.Passage && !w.RecordedPassage,"perfis antigos preservados");
Console.WriteLine("OK passagem nos dois sentidos e limites da segunda sala");
w.Passage=w.Block=true;
w.X=w.CameraX=778*64; w.Z=w.CameraZ=112*64;
for(int i=0;i<180;i++)w.Tick(127,0);
Check(w.X==1676*64,"bloqueio no concreto central");
for(int i=0;i<90;i++)w.Tick(0,-127);
for(int i=0;i<130;i++)w.Tick(127,0);
Check(w.X>2110*64 && w.Z<0,"contorno da barricada");
for(int i=0;i<150;i++)w.Tick(127,0);
Check(w.X==2648*64,"escombros da galeria");
w.Z=540*64;
for(int i=0;i<400;i++)w.Tick(127,0);
Check(w.X==4660*64,"travessia ate o fundo do salao");
w.Begin();
Check(!w.Block && !w.Passage,"limpar estado do bloco");
Console.WriteLine("OK entrada, barreiras e travessia do bloco de celas");

w.Begin();
w.Tick(0,0,0,0,inspect:true,objectives:true,interact:true);
Check(w.LookTicks==0 && !w.Objectives && w.DoorTicks==0,"sem objetivo fora do bloco");
w.Passage=w.Block=true;
w.X=w.CameraX=1250*64; w.Z=w.CameraZ=112*64;
w.Yaw=65210; w.Pitch=423;
w.Tick(0,0,0,0,inspect:true);
Check(w.LookTicks==0,"R3 sem evento mantem a camera livre");
w.TrackEvent(4500,2000,1200);
int lastTilt=537;
for(int i=1;i<=12;i++){
    w.Tick(0,0,100,-90,inspect:true);
    int tilt=w.InterestTilt(537);
    Check(w.LookTicks==i && tilt<lastTilt && w.Yaw==65210 && w.Pitch==423,"R3 aproxima sem alterar a orbita");
    lastTilt=tilt;
}
int firstYaw=w.InterestYaw(w.Yaw);
w.TrackEvent(2550,2000,1400);
w.Tick(0,0,0,0,inspect:true);
Check(w.InterestTilt(537)<lastTilt && w.InterestYaw(w.Yaw)<firstYaw && firstYaw<16384,
      "R3 acompanha o evento pelo arco curto");
w.EventActive=false;
for(int i=0;i<12;i++)w.Tick(0,0,0,0);
Check(w.LookTicks==0 && w.InterestTilt(537)==537 && w.InterestYaw(w.Yaw)==65210,"soltar R3 restaura camera");
for(int i=0;i<910;i++)w.Tick(0,0,0,0);
w.Tick(0,0,0,0,objectives:true,interact:true);
Check(w.Objectives && w.DoorTask && w.DoorTicks==0,"Select consulta a porta, interacao longe nao abre");
w.Yaw=0;
for(int i=0;i<211;i++)w.Tick(0,127,0,0);
Check(w.Z==1245*64 && !w.Objectives && w.DoorTicks==0,"corredor sul acessivel ate a parede");
w.X=Walk.DoorX*64;
w.Tick(0,0,0,0,inspect:true);
Check(w.NearDoor && w.LookDoor,"R3 aponta a porta depois da atualizacao");
w.Tick(0,0,0,0,interact:true);
Check(w.DoorTicks==1 && w.DoorAngle()==0,"Quadrado inicia a interacao");
for(int i=0;i<11;i++)w.Tick(0,0,0,0,interact:true);
Check(w.DoorAngle()==0,"trava da porta");
for(int i=0;i<12;i++){
    int angle=w.DoorAngle();
    w.Tick(0,0,0,0,interact:true);
    Check(w.DoorAngle()>angle && w.DoorAngle()<=16384,"dobradica da porta");
}
Check(w.DoorAngle()==16384,"porta aberta");
for(int i=0;i<110;i++)w.Tick(0,0,0,0,interact:true);
Check(w.DoorTicks==90,"segurar nao repete a acao");
w.Begin();
Check(!w.DoorTask && !w.NearDoor && !w.LookDoor && w.HallTicks==0 && w.DoorTicks==0,"reiniciar objetivos");
Console.WriteLine("OK R3, Select, corredor sul e interacao contextual");
