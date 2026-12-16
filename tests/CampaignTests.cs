using Engrenagens;
using static Engrenagens.CampaignMenu;

static class CampaignTests {
    public static void Run(Action<bool,string> check) {
        for(int choice=0; choice<3; choice++) {
            var m=new CampaignMenu();
            var flow=new CampaignFlow();
            void Tick(int direction=0,bool confirm=false,bool back=false) =>
                m.Tick(confirm,back,direction,true);
            check(!flow.OpeningReady() && !flow.SelectDifficulty(-1) && !flow.SelectDifficulty(3),"early I/O");
            Tick(confirm:true);
            Tick(1);
            Tick(confirm:true);
            check(m.page==Main && m.cue==Silent,"disabled row");
            Tick(-1);
            Tick(confirm:true);
            Tick(back:true);
            check(m.page==Main && m.effect==Still,"cancel navigation in flight");
            foreach(int page in new[]{Campaign,CampaignMenu.Single,Difficulty}) {
                Tick(confirm:true);
                for(int i=0;i<5;i++) Tick();
                check(m.page!=page,"keep current page during transition");
                Tick();
                check(m.page==page && flow.stage==CampaignFlow.Menu,"no load on navigation");
            }
            for(int i=0;i<choice;i++) { Tick(1); Tick(); }
            Tick(confirm:true);
            Tick(back:true);
            check(m.page==Loading && m.difficulty==choice && flow.SelectDifficulty(m.difficulty),"commit difficulty");
            check(!flow.SelectDifficulty(0) && !flow.GameplayReady() && !flow.CanAdvance(0,1643),"wait for opening");
            check(flow.OpeningReady() && !flow.OpeningReady(),"accept opening once");
            check(flow.CanAdvance(1642,1643) && !flow.CanAdvance(1643,1643) && !flow.GiveControl(1643,1643),"wait for gameplay");
            check(flow.GameplayReady() && !flow.GameplayReady() && !flow.GiveControl(1642,1643),"wait for last frame");
            check(flow.GiveControl(1643,1643) && !flow.GiveControl(1643,1643) && flow.stage==CampaignFlow.Gameplay,"handoff once");
            flow.Fail();
            check(!flow.OpeningReady() && !flow.SelectDifficulty(choice) && flow.stage==CampaignFlow.Failed,"failed stream");
        }
        var menu=new CampaignMenu();
        menu.Open(Options,0);
        for(int i=0;i<12;i++) menu.Tick(false,false,1,true);
        check(menu.selected==1,"initial repeat delay");
        menu.Tick(false,false,1,true);
        check(menu.selected==2,"first repeat");
        for(int i=0;i<5;i++) menu.Tick(false,false,1,true);
        check(menu.selected==3 && menu.Disabled(3),"repeat cadence");
        menu.Tick(false,false,1,true);
        menu.Tick(false,false,0,true);
        menu.Tick(false,false,1,true);
        menu.Tick(true,false,0,true);
        check(menu.page==Control && menu.RowCount(false)==3 && menu.RowCount(true)==4,"controller features");
        menu.Adjust(Speed,7);
        menu.Adjust(Invert,1);
        check(menu.LookAxis(106,false)==127 && menu.LookAxis(106,true)==-127,"axis clamp and inversion");
        menu.Open(Audio,2);
        menu.Tick(false,false,-2,true);
        check(menu.music==7 && menu.changed==Music && menu.cue==Decrement,"volume change");
        menu.Open(Game,2);
        menu.Tick(true,false,0,true);
        check(menu.speed==5 && menu.music==8 && menu.invert==0,"restore defaults");
        check(Direction(false,false,false,false,62,-62)==0 && Direction(false,false,false,false,-63,0)==-2,"stick threshold");
        Console.WriteLine("OK menu, options, difficulty and streaming gates");
    }
}
