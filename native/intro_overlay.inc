void subtitles(int tick){
    for(unsigned i=0;i<captionCount;++i){
        const Caption& c=captions[i];
        if(!CampaignOpening::Active(tick,c.first,c.end))continue;
        if(c.text[0].y<210)rect(0,200,320,10,0,2);
        for(const Glyph& g:c.text){
            if(!g.x)break;
            rect(g.x,g.y,12,14,0x808080,1,(g.cell%10)*12,128+(g.cell/10)*14,12,14);
        }
        seenCaptions|=1u<<i;
        return;
    }
}
void letterbox(){
    if(CampaignOpening::Sparks(cursor)){
        Point p=view({CampaignOpening::SparkX,CampaignOpening::SparkY,CampaignOpening::SparkZ},128);
        if(p.z>=nearZ){
            project(p);
            for(int i=0;i<CampaignOpening::SparkCount;++i){
                int age=CampaignOpening::SparkAge(cursor,i);
                rect(p.x+CampaignOpening::SparkLeft(age,i),p.y+CampaignOpening::SparkTop(age,i),
                     2,2,CampaignOpening::SparkColor(age),3);
            }
            rect(p.x-2,p.y-3,5,7,0xd9fcff,3);
        }
    }
    rect(0,0,320,30,0,2);rect(0,210,320,30,0,2);
}
