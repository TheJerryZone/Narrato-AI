export const GATEWAY_VERTEX_SHADER = `
attribute vec2 a_position;
void main() {
  gl_Position = vec4(a_position, 0.0, 1.0);
}
`;

export const GATEWAY_FRAGMENT_SHADER = `
precision highp float;

uniform vec2 u_resolution;
uniform float u_time;
uniform float u_intro;
uniform vec2 u_pointer;
uniform float u_gate_x;
uniform float u_aperture;

const vec3 INK = vec3(0.010, 0.013, 0.030);
const vec3 MIDNIGHT = vec3(0.028, 0.045, 0.110);
const vec3 COBALT = vec3(0.235, 0.420, 1.000);
const vec3 VIOLET = vec3(0.470, 0.380, 0.950);
const vec3 AMBER = vec3(1.000, 0.700, 0.360);
const vec3 STONE = vec3(0.016, 0.020, 0.036);

const float CAMERA_HEIGHT = 1.0;
const float CORRIDOR = 2.6;
const float PILLAR_WIDTH = 1.15;
const float PILLAR_DEPTH = 1.6;
const float PILLAR_HEIGHT = 34.0;
const float SPACING = 4.2;
const int PILLARS = 9;

float hash(vec2 p) {
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}

float phase(float start, float end) {
  return smoothstep(start, end, u_intro);
}

vec3 fogColor(float sy, float sx) {
  float glow = exp(-length(vec2(sx * 1.4, sy * 0.9)) * 3.2);
  return mix(MIDNIGHT * 0.55, COBALT * 0.32 + VIOLET * 0.05, glow * phase(0.15, 0.7));
}

void main() {
  vec2 uv = (gl_FragCoord.xy - 0.5 * u_resolution) / u_resolution.y;
  float horizon = 0.0 + u_pointer.y * 0.012;
  float camX = u_pointer.x * 0.22;
  float travel = u_time * 0.32 + (1.0 - phase(0.0, 1.0)) * 7.0;

  float sx = uv.x - u_gate_x;
  float sy = uv.y - horizon;

  vec3 color = mix(INK, MIDNIGHT, exp(-abs(sy) * 5.5) * 0.7);

  float gateHeight = 0.27;
  float gateWidth = 0.016 * u_aperture;
  float gateIgnite = phase(0.05, 0.38);
  float glow = length(vec2(sx * 0.85, (sy - gateHeight * 0.45) * 0.5));
  color += COBALT * 0.20 * exp(-glow * 5.5) * gateIgnite;
  color += VIOLET * 0.07 * exp(-glow * 2.0) * phase(0.2, 0.7);

  float gateMask = smoothstep(-0.002, 0.004, sy) * smoothstep(gateHeight + 0.004, gateHeight - 0.012, sy);
  float halo = exp(-abs(sx) / gateWidth * 1.6) * gateMask;
  float slit = smoothstep(gateWidth * 0.32, 0.0, abs(sx)) * gateMask;
  float frame = smoothstep(0.0025, 0.0, abs(abs(sx) - gateWidth * 3.2)) * smoothstep(-0.002, 0.004, sy)
    * smoothstep(gateHeight + 0.05, gateHeight + 0.02, sy) * 0.18;
  color += mix(COBALT, vec3(0.86, 0.92, 1.0), 0.55) * halo * 0.85 * gateIgnite;
  color += mix(AMBER, vec3(1.0, 0.96, 0.9), 0.45) * slit * 1.35 * gateIgnite;
  color += vec3(0.55, 0.65, 0.95) * frame * phase(0.3, 0.6);

  if (sy < 0.0) {
    float floorDepth = CAMERA_HEIGHT / max(-sy, 0.0008);
    float worldX = sx * floorDepth - camX;
    float path = exp(-abs(worldX) / 0.9) * exp(-floorDepth * 0.035) * smoothstep(1.2, 7.0, floorDepth);
    float reflection = exp(-abs(sx) / (gateWidth * (2.0 + floorDepth * 0.08)) * 1.4)
      * smoothstep(gateHeight * 0.9, 0.0, -sy * 1.6);
    float seams = smoothstep(0.035, 0.0, abs(fract(floorDepth * 0.25 + travel * 0.25) - 0.5) - 0.465)
      * exp(-floorDepth * 0.06) * 0.35;
    float floorLight = phase(0.2, 0.65);
    color = mix(color, STONE, 0.7);
    color += COBALT * path * 0.07 * floorLight;
    color += mix(COBALT, AMBER, 0.25) * reflection * 0.32 * gateIgnite;
    color += vec3(0.45, 0.55, 0.9) * seams * path * floorLight;
  }

  float structures = phase(0.32, 0.85);
  for (int i = PILLARS - 1; i >= 0; i--) {
    float depth = float(i) * SPACING + SPACING - mod(travel, SPACING) + 1.2;
    float fade = smoothstep(float(PILLARS) * SPACING, float(PILLARS - 2) * SPACING, depth)
      * smoothstep(0.9, 2.4, depth);
    for (int side = 0; side < 2; side++) {
      float dir = side == 0 ? 1.0 : -1.0;
      float inner = dir * CORRIDOR - camX;
      float outer = dir * (CORRIDOR + PILLAR_WIDTH) - camX;
      float px = sx;

      float innerNear = inner / depth;
      float innerFar = inner / (depth + PILLAR_DEPTH);
      float lo = min(innerNear, innerFar);
      float hi = max(innerNear, innerFar);
      if (px > lo && px < hi) {
        float faceDepth = inner / px;
        float bottom = -CAMERA_HEIGHT / faceDepth;
        float top = (PILLAR_HEIGHT - CAMERA_HEIGHT) / faceDepth;
        if (sy > bottom && sy < top) {
          float worldY = sy * faceDepth + CAMERA_HEIGHT;
          float heightFade = exp(-max(worldY - CAMERA_HEIGHT, 0.0) * 0.16);
          float lit = exp(-faceDepth * 0.09) * heightFade;
          float tiers = smoothstep(0.05, 0.0, abs(fract(worldY / 3.2) - 0.5) - 0.44) * 0.5;
          float seam = smoothstep(0.035, 0.0, abs(fract((faceDepth - depth) / PILLAR_DEPTH * 3.0) - 0.5) - 0.46);
          float alpha = fade * structures;
          vec3 face = mix(STONE * 1.3, COBALT * 0.24 + VIOLET * 0.04, lit);
          face *= 1.0 - tiers * 0.55 - seam * 0.35;
          face += AMBER * 0.05 * lit * exp(-max(worldY, 0.0) * 0.9);
          color = mix(color, mix(fogColor(sy, sx), face, exp(-faceDepth * 0.045)), alpha);
        }
      }

      float frontLo = min(inner, outer) / depth;
      float frontHi = max(inner, outer) / depth;
      float bottom = -CAMERA_HEIGHT / depth;
      float top = (PILLAR_HEIGHT - CAMERA_HEIGHT) / depth;
      if (px > frontLo && px < frontHi && sy > bottom && sy < top) {
        float edge = abs(px - inner / depth) * depth;
        float frontY = sy * depth + CAMERA_HEIGHT;
        float rim = smoothstep(0.05, 0.0, edge) * exp(-depth * 0.06) * exp(-max(frontY - CAMERA_HEIGHT, 0.0) * 0.12);
        vec3 front = STONE * 0.8 + MIDNIGHT * 0.18 * exp(-max(frontY, 0.0) * 0.25);
        front += COBALT * rim * 0.55;
        float alpha = fade * structures;
        color = mix(color, mix(fogColor(sy, sx), front, exp(-depth * 0.04)), alpha);
      }
    }
  }

  float worlds = phase(0.68, 1.0);
  for (int i = 0; i < 7; i++) {
    float fi = float(i);
    vec2 star = vec2((hash(vec2(fi, 3.1)) - 0.5) * 0.62, gateHeight + 0.07 + hash(vec2(fi, 9.7)) * 0.16);
    float d = length(vec2(sx, sy) - star);
    float twinkle = 0.75 + 0.25 * sin(u_time * (0.6 + fi * 0.13) + fi * 2.1);
    vec3 tint = mix(COBALT, i == 3 ? AMBER : VIOLET, 0.35 + 0.3 * hash(vec2(fi, 1.7)));
    color += tint * (exp(-d * 420.0) * 1.1 + exp(-d * 60.0) * 0.06) * twinkle * worlds;
  }

  vec2 cell = floor(vec2(uv.x * 46.0, uv.y * 46.0 - u_time * 0.35));
  float mote = step(0.985, hash(cell));
  vec2 local = fract(vec2(uv.x * 46.0, uv.y * 46.0 - u_time * 0.35)) - 0.5;
  float shaft = exp(-abs(sx) * 6.0) * smoothstep(-0.25, 0.25, sy) * smoothstep(0.55, 0.1, sy);
  color += vec3(0.6, 0.7, 1.0) * mote * exp(-dot(local, local) * 90.0) * shaft * 0.35 * phase(0.4, 0.9);

  color *= mix(1.0, 0.25, smoothstep(0.05, 0.5, uv.y));
  color *= smoothstep(1.25, 0.25, length(uv * vec2(0.8, 1.15)));
  color = 1.0 - exp(-color * 1.6);
  color = pow(color, vec3(0.92));
  color += (hash(gl_FragCoord.xy + fract(u_time) * 91.0) - 0.5) * 0.018;
  gl_FragColor = vec4(color, 1.0);
}
`;
