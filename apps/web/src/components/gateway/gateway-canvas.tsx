"use client";

import { useEffect, useRef, useState } from "react";
import {
  GATEWAY_FRAGMENT_SHADER,
  GATEWAY_VERTEX_SHADER,
} from "@/components/gateway/gateway-shader";

interface GatewayCanvasProps {
  introDurationMs: number;
  playIntro: boolean;
  animate: boolean;
  gateX?: number;
  aperture?: number;
  className?: string;
}

function compile(gl: WebGLRenderingContext, type: number, source: string) {
  const shader = gl.createShader(type);
  if (!shader) return null;
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    gl.deleteShader(shader);
    return null;
  }
  return shader;
}

function createProgram(gl: WebGLRenderingContext) {
  const vertex = compile(gl, gl.VERTEX_SHADER, GATEWAY_VERTEX_SHADER);
  const fragment = compile(gl, gl.FRAGMENT_SHADER, GATEWAY_FRAGMENT_SHADER);
  if (!vertex || !fragment) return null;
  const program = gl.createProgram();
  if (!program) return null;
  gl.attachShader(program, vertex);
  gl.attachShader(program, fragment);
  gl.linkProgram(program);
  gl.deleteShader(vertex);
  gl.deleteShader(fragment);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    gl.deleteProgram(program);
    return null;
  }
  return program;
}

export function GatewayCanvas({
  introDurationMs,
  playIntro,
  animate,
  gateX = 0,
  aperture = 1,
  className,
}: GatewayCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const gl = canvas.getContext("webgl", {
      antialias: false,
      alpha: false,
      powerPreference: "low-power",
      preserveDrawingBuffer: false,
    });
    const program = gl ? createProgram(gl) : null;
    if (!gl || !program) {
      setFailed(true);
      return;
    }

    const buffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(
      gl.ARRAY_BUFFER,
      new Float32Array([-1, -1, 3, -1, -1, 3]),
      gl.STATIC_DRAW,
    );
    gl.useProgram(program);
    const position = gl.getAttribLocation(program, "a_position");
    gl.enableVertexAttribArray(position);
    gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);

    const uniforms = {
      resolution: gl.getUniformLocation(program, "u_resolution"),
      time: gl.getUniformLocation(program, "u_time"),
      intro: gl.getUniformLocation(program, "u_intro"),
      pointer: gl.getUniformLocation(program, "u_pointer"),
      gateX: gl.getUniformLocation(program, "u_gate_x"),
      aperture: gl.getUniformLocation(program, "u_aperture"),
    };

    const pointer = { x: 0, y: 0, targetX: 0, targetY: 0 };
    const start = performance.now();
    let frame = 0;
    let visible = true;
    let lastDraw = 0;

    const resize = () => {
      const scale = Math.min(window.devicePixelRatio || 1, 1.5);
      const pixels = canvas.clientWidth * canvas.clientHeight * scale * scale;
      const budget = pixels > 2_400_000 ? Math.sqrt(2_400_000 / pixels) : 1;
      canvas.width = Math.max(1, Math.round(canvas.clientWidth * scale * budget));
      canvas.height = Math.max(1, Math.round(canvas.clientHeight * scale * budget));
      gl.viewport(0, 0, canvas.width, canvas.height);
    };

    const draw = (now: number) => {
      const elapsed = now - start;
      const intro = playIntro ? Math.min(elapsed / introDurationMs, 1) : 1;
      pointer.x += (pointer.targetX - pointer.x) * 0.04;
      pointer.y += (pointer.targetY - pointer.y) * 0.04;
      gl.uniform2f(uniforms.resolution, canvas.width, canvas.height);
      gl.uniform1f(uniforms.time, animate ? elapsed / 1000 : 4);
      gl.uniform1f(uniforms.intro, intro);
      gl.uniform2f(uniforms.pointer, pointer.x, pointer.y);
      gl.uniform1f(uniforms.gateX, gateX);
      gl.uniform1f(uniforms.aperture, aperture);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    };

    const loop = (now: number) => {
      frame = requestAnimationFrame(loop);
      if (!visible || now - lastDraw < 1000 / 60 - 2) return;
      lastDraw = now;
      draw(now);
    };

    const onPointer = (event: PointerEvent) => {
      pointer.targetX = (event.clientX / window.innerWidth - 0.5) * 2;
      pointer.targetY = (event.clientY / window.innerHeight - 0.5) * -2;
    };
    const onVisibility = () => {
      visible = document.visibilityState === "visible";
    };
    const observer = new ResizeObserver(() => {
      resize();
      if (!animate) draw(performance.now());
    });

    resize();
    observer.observe(canvas);
    if (animate) {
      window.addEventListener("pointermove", onPointer, { passive: true });
      document.addEventListener("visibilitychange", onVisibility);
      frame = requestAnimationFrame(loop);
    } else {
      draw(performance.now());
    }

    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      window.removeEventListener("pointermove", onPointer);
      document.removeEventListener("visibilitychange", onVisibility);
      gl.deleteBuffer(buffer);
      gl.deleteProgram(program);
    };
  }, [animate, aperture, gateX, introDurationMs, playIntro]);

  if (failed) {
    return <div aria-hidden="true" className={`gateway-fallback ${className ?? ""}`} />;
  }

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className={`gateway-fallback ${className ?? ""}`}
    />
  );
}
