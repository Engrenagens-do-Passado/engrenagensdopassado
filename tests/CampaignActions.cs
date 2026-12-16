using Engrenagens;
using A = Engrenagens.CampaignInput;
using T = Engrenagens.CampaignTimeline;
using H = Engrenagens.CampaignHud;

static class CampaignActions {
    public static void Run(Action<bool,string> check) {
        for(int i=0;i<256;i++){
            int value=A.Actions((i&1)!=0,(i&2)!=0,(i&8)!=0,(i&32)!=0,(i&16)!=0,(i&64)!=0,(i&128)!=0);
            check(value==(i&~4),"action byte and reserved bit");
        }
        var clock=new T();
        foreach(bool recorded in new[]{true,false})
        foreach(int key in new[]{A.Fire,A.Aim}){
            clock.Reset();
            int expected=(recorded==(key==A.Fire))?T.Combat:T.Training;
            check(!clock.Tick(0,recorded,false) && clock.age==-1 && !clock.done && clock.blocked==0,"reset");
            int sound=0;
            for(int i=0;i<=T.Prompt;i++){
                bool frozen=clock.Tick(i>=290?key:0,recorded,i==0);
                if(clock.ChoiceSound())sound++;
                check(clock.Caption()==(i<66?6:i<134?7:i<194?8:i<278?9:-1),"question caption");
                check(frozen==(i>=8) && clock.waiting==(i==294),"hold before dialog");
            }
            check(sound==1 && clock.route==T.Pending,"one cue and no selection on hold");
            clock.Tick(A.Triggers,recorded,false);
            clock.Tick(key,recorded,false);
            check(clock.waiting,"simultaneous triggers do not select");
            clock.Tick(0,recorded,false);
            for(int i=0;i<=T.Return;i++){
                bool hold=clock.Tick(key,recorded,false);
                int line=expected==T.Combat?10:12;
                check(clock.Caption()==(i>=22 && i<146?line:i>=151 && i<202?line+1:-1),"answer captions");
                check(clock.route==expected && !clock.waiting && clock.blocked==key && hold==(i<203),"answer hold");
                if(i==0 || i>=72)check(clock.CameraWeight()==(i==0?256:0),"camera release");
            }
            clock.Tick(0,recorded,false);
            check(clock.done && clock.blocked==0,"unlock after release");
        }
        check(T.Footstep(1,5119,5120) && !T.Footstep(0,5119,5120),"moving footstep");
        var h=new H();
        h.Update(132,-1,false,false,-1,0,0,false,false,false,false,0);
        check(h.objective==H.Leave && h.light==6,"fade");
        h.Update(133,-1,false,false,-1,0,0,false,false,false,false,0);
        check(h.objective==H.Hidden,"end fade");
        void Hall(int t=1,int door=0,bool g=false,bool task=false,bool near=false,int look=0) =>
            h.Update(900,500,false,true,-1,t,door,g,task,near,true,look);
        Hall();
        check(h.objective==H.Inspect,"inspect cue");
        Hall(look:1);
        check(h.objective==H.Hidden,"looking");
        Hall(g:true);
        check(h.objective==H.Leave,"show objective");
        Hall(930,task:true,near:true);
        check(h.objective==H.Door && h.notice==H.Reminder && h.action==H.Action,"door");
        Hall(1080,task:true);
        check(h.objective==H.Hidden && h.notice==H.Hidden && h.action==H.Hidden,"clear prompts");
        Hall(door:24);
        check(h.objective==H.Opened,"open");
        Hall(door:90);
        check(h.objective==H.Hidden,"finished");
        check(H.Reticle(128,0) && !H.Reticle(127,0) && H.Reticle(0,1),"reticle");
        check(H.Segments(0)==0 && H.Segments(1)==1 && H.Segments(66)==24 && H.Segments(54)==20,"gauge");
        check(!H.ShowAmmo(0) && H.ShowAmmo(1),"ammo timeout");
    }
}
