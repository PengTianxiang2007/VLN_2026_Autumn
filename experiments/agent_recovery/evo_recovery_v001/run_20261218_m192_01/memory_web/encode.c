/* Encode recorded RGB frames without cropping or resampling. Inputs and outputs are TSV. */
#include <png.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
extern size_t WebPEncodeRGB(const unsigned char *,int,int,int,float,unsigned char **);
extern void WebPFree(void *);
int main(void){
    char line[8192];
    while(fgets(line,sizeof line,stdin)){
        char *from=strtok(line,"\t"), *to=strtok(NULL,"\r\n");
        if(!from||!to)return 2;
        png_image img={0};img.version=PNG_IMAGE_VERSION;
        if(!png_image_begin_read_from_file(&img,from)){fprintf(stderr,"%s\n",img.message);return 3;}
        img.format=PNG_FORMAT_RGB;
        unsigned char *data=malloc(PNG_IMAGE_SIZE(img)), *out=NULL;
        if(!data||!png_image_finish_read(&img,NULL,data,0,NULL))return 4;
        size_t n=WebPEncodeRGB(data,img.width,img.height,img.width*3,84.f,&out);
        FILE *f=fopen(to,"wb");
        if(!n||!f||fwrite(out,1,n,f)!=n||fclose(f))return 5;
        printf("%d %d %zu\n",img.width,img.height,n);
        WebPFree(out);free(data);png_image_free(&img);
    }
    return 0;
}
