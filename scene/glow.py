"""Makes bright things bleed a little light."""

from direct.filter.FilterManager import FilterManager
from direct.showbase.ShowBase import ShowBase
from panda3d.core import FrameBufferProperties, NodePath, Shader, Texture

QUAD = """#version 120
uniform mat4 p3d_ModelViewProjectionMatrix;
attribute vec4 p3d_Vertex;
attribute vec2 p3d_MultiTexCoord0;
varying vec2 uv;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    uv = p3d_MultiTexCoord0;
}
"""
BRIGHT = """#version 120
uniform sampler2D source;
varying vec2 uv;
void main() {
    vec3 color = texture2D(source, uv).rgb;
    float peak = max(color.r, max(color.g, color.b));
    gl_FragColor = vec4(color * smoothstep(0.25, 0.9, peak), 1.0);
}
"""
BLUR = """#version 120
uniform sampler2D source;
uniform vec2 direction;
varying vec2 uv;
void main() {
    vec3 sum = vec3(0.0);
    float total = 0.0;
    for (int i = -10; i <= 10; i++) {
        float weight = exp(-float(i * i) / 40.0);
        sum += texture2D(source, uv + direction * float(i)).rgb * weight;
        total += weight;
    }
    gl_FragColor = vec4(sum / total, 1.0);
}
"""
FINAL = """#version 120
uniform sampler2D source;
uniform sampler2D halo;
varying vec2 uv;
void main() {
    vec3 color = texture2D(source, uv).rgb + texture2D(halo, uv).rgb * 0.9;
    float away = distance(uv, vec2(0.5));
    gl_FragColor = vec4(color * (1.0 - 0.4 * away * away), 1.0);
}
"""


class Glow:
    """Redraws the 3D picture with a soft halo around its lights."""

    _SOFTNESS = 1 / 270     # of the window's height, per blur step

    def __init__(self, base: ShowBase) -> None:
        """Set up the filters; works is False if the computer cannot."""
        self._manager = FilterManager(base.win, base.cam)
        self._blurs: list[tuple[NodePath, bool]] = []
        self.works = self._build()
        if not self.works:
            self.remove()

    def update(self, aspect: float) -> None:
        """Keep the halo round when the window changes shape."""
        for quad, sideways in self._blurs:
            quad.setShaderInput("direction", (
                (self._SOFTNESS / aspect, 0.0) if sideways
                else (0.0, self._SOFTNESS)))

    def remove(self) -> None:
        """Draw straight to the window again."""
        self._blurs.clear()
        self._manager.cleanup()

    def _build(self) -> bool:
        """Chain the filters; return whether all of them were created."""
        scene, bright, wide, halo = (Texture() for _ in range(4))
        smooth = FrameBufferProperties()
        smooth.setMultisamples(4)
        final = self._manager.renderSceneInto(colortex=scene, fbprops=smooth)
        if final is None:
            return False
        for target, code, source in ((bright, BRIGHT, scene),
                                     (wide, BLUR, bright),
                                     (halo, BLUR, wide)):
            quad = self._manager.renderQuadInto(colortex=target, div=3)
            if quad is None:
                return False
            quad.setShader(Shader.make(Shader.SL_GLSL, QUAD, code))
            quad.setShaderInput("source", source)
            if code is BLUR:
                self._blurs.append((quad, target is wide))
        self.update(16 / 9)
        final.setShader(Shader.make(Shader.SL_GLSL, QUAD, FINAL))
        final.setShaderInput("source", scene)
        final.setShaderInput("halo", halo)
        return True
