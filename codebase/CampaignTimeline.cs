namespace Engrenagens {
    // The branch clock runs at simulation rate, including ticks between draws.
    public sealed class CampaignTimeline {
        public const int Pending=0, Combat=1, Training=2, Prompt=294, Return=203;
        public int elapsed, age=-1, response=-1, route, previous, blocked;
        public bool waiting, done;

        public void Reset() {
            age=response=-1;
            elapsed=route=previous=blocked=0;
            waiting=done=false;
        }

        // The caller supplies either the world trigger or the recorded cue.
        // A held choice must be released before it can aim or fire in gameplay.
        public bool Tick(int actions,bool recorded,bool arrived) {
#if __cplusplus
            int triggers=actions&CampaignInput::Triggers;
#else
            int triggers=actions&CampaignInput.Triggers;
#endif
            int edge=triggers&~previous;
            previous=triggers;
            blocked&=triggers;
            elapsed++;
            if(done || (age<0 && !arrived)) return false;
            age++;
            if(route!=Pending) {
                response++;
                if(response>=Return) {
                    done=true;
                    return false;
                }
            } else if(age>=Prompt) {
                waiting=true;
#if __cplusplus
                int choice=CampaignInput::Choice(actions,recorded);
#else
                int choice=CampaignInput.Choice(actions,recorded);
#endif
                if(edge!=0 && choice!=Pending) {
                    route=choice;
                    response=0;
                    waiting=false;
                    blocked=triggers;
                }
            }
            return age>=8;
        }

        public bool ChoiceSound() { return age==Prompt-7 && !done; }

        // The opening question spans four caption panels but uses one sound.
        // Each reply starts once, even when the player waits at the prompt.
        public int VoiceCue() {
            if(done) return -1;
            if(age==0) return 0;
            if(response==22 || response==151) return Caption()-9;
            return -1;
        }

        // Each line indexes the same localized table on every platform.
        public int Caption() {
            if(done || age<0 || waiting) return -1;
            if(response>=0) {
                int first=route==Combat?10:12;
                if(response>=22 && response<146) return first;
                if(response>=151 && response<202) return first+1;
                return -1;
            }
            return age<66?6:age<134?7:age<194?8:age<278?9:-1;
        }

        public int CameraWeight() {
            if(age<7 || done) return 0;
            int t=(age-7)*256/59;
            if(response>20) t=(72-response)*256/52;
            t=t<0?0:t>256?256:t;
            return t*t*(768-2*t)>>16;
        }

        public static bool Footstep(int speed,int before,int phase) {
            return speed>0 && before/(20*256)!=phase/(20*256);
        }
    };
}
