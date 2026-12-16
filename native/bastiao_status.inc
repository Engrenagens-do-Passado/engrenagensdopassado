// Common in-game indicators. Only button legends depend on the controller.
struct BattleHints {
    const char *run, *cover, *ride, *peek, *shoulder, *open, *exit;
};
constexpr BattleHints psHints{
    "L3 CORRER  /  X JUNTO AO MURO","X  COBERTURA","VIAJAR NO DENTE   /   O SOLTAR",
    "L2 ESPIAR   R2 PULSO   O SOLTAR","RESISTA   /   R3 TROCAR OMBRO",
    "TRIANGULO   /   ABRIR LACRE","TRIANGULO   /   EXTRAIR"};
constexpr BattleHints n64Hints{
    "L CORRER  /  A JUNTO AO MURO","A  COBERTURA","VIAJAR NO DENTE   /   B SOLTAR",
    "Z ESPIAR   R PULSO   B SOLTAR","RESISTA   /   DIR TROCAR OMBRO",
    "B   /   ABRIR LACRE","B   /   EXTRAIR"};
void battleHud(const BattleHints& hints){
    rect(217,15,87,45,dark);
    label(221,40,"+",ivory);rect(231,41,sim.Health*68/100,5,sim.Health<33?0xec4733:ivory,3);
    label(221,49,">",gold);rect(231,50,sim.Heat*68/100,4,gold,3);
    label(223,19,"A",sim.Flags&1?ice:ivory);label(239,19,"B",sim.Flags&2?ice:ivory);
    if(sim.Flags&1)rect(222,28,8,3,ice,3);
    if(sim.Flags&2)rect(238,28,8,3,ice,3);
    clockface(268,20,(Siege::Limit-sim.Time)/30);
    rect(132,16,56,4,dark);rect(132,16,sim.Phase*56/150,4,sim.Phase>=93?gold:ice,3);
    if(sim.Phase>=93){rect(128,24,64,13,dark);center(27,sim.Phase>=118?"GIRO >>":"! SINO !",gold);}
    // Bearing rail and attack direction cues stay inside the 4:3 safe area.
    for(int j=0;j<3;j++){
        if(j<2 && (sim.Flags&(1<<j)))continue;
        if(sim.Lock || (j==2 && sim.Flags!=3))continue;
        Point goal=view(j==2?0:(j==0?-1310:1310),245,j==2?1510:0);
        int dir=goal.x<0?-1:1;
        int x=goal.z<50?160+dir*133:clamp(160+goal.x*focus/goal.z,27,293);
        int y=66;
        rect(x-9,y-2,19,12,dark,3);
        label(x-2,y,j==0?"A":j==1?"B":">",gold);
        if(x==27||x==293)label(x+dir*6-2,y,dir<0?"<":">",ice);
    }
    for(int j=0;j<4;j++){
        if(!sim.Life[j] || sim.Wave==0)continue;
        Point threat=view(sim.Ex[j],175,sim.Ez[j]);
        if(threat.z>60 && ab(threat.x)*focus<threat.z*150){
            int depth=threat.z;
            project(threat);
            if(depth<1450 && threat.y>55 && threat.y<185 && sim.Clear(sim.Px,sim.Pz,sim.Ex[j],sim.Ez[j],sim.Cover)){
                rect(threat.x-11,threat.y-7,22,5,dark,3);
                rect(threat.x-10,threat.y-6,sim.Life[j]*4,3,sim.Wind[j]<17?ivory:0xf14f32,2);
            }
        }else if(sim.Wind[j]<=20 || Siege::Length(threat.x,threat.z)<480){
            int x=threat.x<0?21:293;
            label(x,threat.z<0?173:111,threat.x<0?"<":">",0xff613a,2);
        }
    }
    if(sim.Lock>0){
        rect(93,181,134,14,dark,3);label(99,185,"ONDA",gold);
        number(129,185,sim.Beat+1,ivory,1);label(136,185,"/3",ivory);
        label(158,185,"FIM",gold);clockface(185,185,(sim.Lock+29)/30);
    }
    if(sim.Hurt>10){rect(8,42,4,148,0xd83426);rect(308,42,4,148,0xd83426);}
    int tx=160,ty=horizon+22;
    if(sim.Target>=0){
        Point p=view(sim.Ex[sim.Target],122,sim.Ez[sim.Target]);
        if(p.z>35){project(p);tx=clamp(p.x,20,300);ty=clamp(p.y,43,197);}
    }
    int color=sim.Target>=0?gold:ivory;
    if(sim.Flash>0 && sim.Target>=0){
        for(int i=0;i<7;i++)rect(143+(tx-143)*i/7,142+(ty-142)*i/7,3,2,ice);
        rect(tx-3,ty-3,6,6,ice);
    }
    if(sim.Peek || sim.Cover<0){
        rect(tx-8,ty,5,2,color);rect(tx+4,ty,5,2,color);rect(tx,ty-7,2,5,color);rect(tx,ty+3,2,5,color);
    }
    const char* hint=sim.Flags==3?"NORTE   /   EXTRAIR NO PORTAO":sim.Flags==2?"OESTE   /   LACRE A":sim.Flags==1?"LESTE   /   LACRE B":"LACRES A E B   /   PELOS FLANCOS";
    if(sim.Time<180)hint=hints.run;
    if(sim.Near(sim.Px,sim.Pz,122)>=0)hint=hints.cover;
    if(sim.Cover>=0)hint=sim.Cover<8?hints.ride:hints.peek;
    if(sim.Lock>0 && sim.Cover<0)hint=hints.shoulder;
    if(sim.Hot)hint="CALOR !   /   RECOLHA-SE";
    if(!sim.Hot && !sim.Lock && Siege::Length(ab(sim.Px)-1310,sim.Pz)<185)hint=(sim.Flags&(sim.Px<0?1:2))?"LACRE ABERTO":hints.open;
    if(sim.Flags==3&&!sim.Lock&&sim.Drain<90)hint="PORTAO EM MOVIMENTO";
    if(sim.Drain>=90&&sim.Pz>1230&&ab(sim.Px)<200)hint=hints.exit;
    rect(55,204,210,17,dark);center(209,hint,ivory);
}
