void label(int x,int y,const char* str,int color,int size=1){
    while(*str){
        int ch=*str++-32;
        if(ch>0)rect(x,y,5*size,7*size,color,1,(ch%16)*8,64+(ch/16)*8,5,7);
        x+=6*size;
    }
}
void center(int y,const char* str,int color,int size=1){
    int n=0;while(str[n])n++;
    label(160-3*n*size,y,str,color,size);
}
void number(int x,int y,int n,int color,int digits=2){
    char buf[6]={};
    for(int j=digits;j>0;){buf[--j]='0'+n%10;n/=10;}
    label(x,y,buf,color);
}
