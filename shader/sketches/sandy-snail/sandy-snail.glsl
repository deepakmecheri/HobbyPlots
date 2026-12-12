#define PI 3.14159265359
#include '../../lib/lygia/math/rotate2d.glsl'
#iUniform float rings = 25.0 in { 1.0, 100.0 }

vec2 origin = vec2(0.0, 0.0);

float snail(float d) {
    // float d = distance(origin, uv);
    float val = sin(d*PI*rings);
    val = smoothstep(-0.3, 0.0, val);
    // float val = smoothstep(0.49,0.51,d);
    return val;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = (fragCoord.xy-0.5*iResolution.xy)/iResolution.x;
    // Normalize to [-1, 1]
    // uv = 2.0*(uv - 0.5);
    uv = uv * rotate2d(-PI*iTime);
    if (uv.y<0.0)
        uv.x -= 2.0/rings;
    float d = distance(origin, uv);
    vec3 yellow = vec3(1.0, 1.0, 0.0);
    vec3 col = vec3(yellow*snail(d));
    fragColor = vec4(col, 1.0);
}