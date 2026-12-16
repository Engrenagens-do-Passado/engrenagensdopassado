#pragma once
namespace Engrenagens {
// Additional cases never consume replay commands or modify the running scene.
inline unsigned verifyActions(){
    using A=CampaignInput;
    using T=CampaignTimeline;
    using H=CampaignHud;
    Walk actor{};
    actor.Begin();
    unsigned result=0;
    applyActions(actor,0,0,0,0,padActions(Siege::R2));
    if(actor.Shot && actor.Rounds==305 && H::Reticle(actor.AimWeight,actor.ActionTicks))result|=1;
    actor.Begin();
    for(int i=0;i<30;i++)applyActions(actor,0,127,48,10,padActions(Siege::R2|Siege::L2));
    if(actor.AimWeight==256 && actor.Rounds==294 && actor.Gauge==54 &&
        H::Segments(actor.Gauge)==20 && H::ShowAmmo(actor.HudTicks))result|=2;
    actor.Begin();
    T clock{};
    unsigned lines=0;
    for(int i=0;i<=T::Prompt+T::Return+2;i++){
        int keys=i>T::Prompt?padActions(Siege::R2):0;
        bool hold=clock.Tick(keys,false,i==0);
        applyActions(actor,0,0,0,0,hold?0:keys&~clock.blocked);
        auto view=resolveHud(actor,clock);
        if(view.caption>=0 && view.caption<19)lines|=1u<<view.caption;
        if(view.choice!=(i==T::Prompt))return result;
    }
    if(clock.done && clock.route==T::Training && lines==0x33c0 && actor.Rounds==306)result|=4;
    clock.Tick(0,false,false);
    clock.Tick(A::Fire,false,false);
    applyActions(actor,0,0,0,0,A::Fire&~clock.blocked);
    if(actor.Shot && actor.Rounds==305)result|=8;
    if(A::Choice(A::Aim,false)==T::Combat && A::Choice(A::Fire,true)==T::Combat &&
       A::Choice(A::Aim,true)==T::Training && A::Choice(A::Triggers,false)==T::Pending)result|=16;
    return result;
}
}
