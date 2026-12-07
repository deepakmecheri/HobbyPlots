#define PI 3.14159265359
// #iUniform float speed = 1.0 in { 0.0, 5.0 }

float f1(float x)
{
    //return pow(sin(PI*x), 2.0);
    //return sin(x*PI);
    //return 0.5*sin(iTime)*(1.+sin(x*PI));
    // return 0.5*(1.+sin(iTime)*sin(x*PI));
    return 0.8*sin(iTime)*sin(x*PI);
}

float f2(float x)
{
    //return pow(sin(PI*x), 2.0);
    // return 0.9*f1(x);
    return 0.1*(1.0-cos(x*2.0*PI));
}

float plotStrength(float y, float f_y)
{
    return smoothstep(0.09, 0.0, abs(f_y-y));
}

vec3 plotGraph(vec2 uv, float f_y, vec3 line_col)
{
    return plotStrength(uv.y, f_y) * line_col;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;
    
    float y1 = 0.25*(1.0+f1(uv.x)+f2(uv.x)) + 0.25*cos(iTime);
    float y2 = 0.5*(1.0+f1(uv.x)-f2(uv.x));
    
    vec3 line_col = vec3(1.0);
    
    vec3 col1 = plotGraph(uv, y1, line_col);
    vec3 col2 = plotGraph(uv, y2, line_col);
    vec3 col = max(col1, col2);
    // vec3 col = col1;
    // Output to screen
    fragColor = vec4(col,1.0);
}