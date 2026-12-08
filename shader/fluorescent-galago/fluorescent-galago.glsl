#define PI 3.14159265359
#iUniform float outer_radius = 0.6 in { 0.0, 1.0 }
#iUniform float inner_radius = 0.4 in { 0.0, 1.0 }
#iUniform float sharpness = 50.0 in { 1.0, 100.0 }
#iUniform float A1 = 0.6 in { 0.0, 2.0 }
#iUniform float A2 = 0.6 in { 0.0, 2.0 }
#iUniform float A3 = 0.6 in { 0.0, 2.0 }
#iUniform float A4 = 0.6 in { 0.0, 2.0 }
#iUniform float w1 = 0.6 in { 0.0, 10.0 }
#iUniform float w2 = 0.6 in { 0.0, 10.0 }
#iUniform float w3 = 0.6 in { 0.0, 10.0 }
#iUniform float w4 = 0.6 in { 0.0, 10.0 }

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;
    // Normalize to [-1, 1]
    uv = 2.0*(uv - 0.5);
    mat2 T = mat2(
        vec2(A1*cos(iTime*w1), A2*cos(w2*iTime)),
        vec2(1.0, A4*sin(w4*iTime))
    );
    uv = T*uv;
    vec2 origin = vec2(0.0, 0.0);
    float d = distance(origin, uv);
    vec3 col = 
        vec3(smoothstep(outer_radius, outer_radius - (1./sharpness), d))
        - vec3(smoothstep(inner_radius, inner_radius - (1./sharpness), d));
    fragColor = vec4(col,1.0);
}