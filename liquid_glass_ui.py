import base64
import concurrent.futures
import contextlib
import ctypes
import json
import os
import queue
import secrets
import shutil
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from pathlib import Path

import webview

import keymapper


HTML_TEMPLATE = r'''<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>VietDroid</title>
  <style>
    :root {
      --bg-base: #070b14;
      --text-main: #f1f5f9;
      --text-soft: #cbd5e1;
      --text-muted: #94a3b8;
      --cyan: #22d3ee;
      --blue: #2563eb;
      --emerald: #34d399;
      --rose: #fb7185;
      --amber: #fcd34d;
    }
    * { box-sizing: border-box; }
    html, body {
      margin: 0;
      padding: 0;
      width: 100%;
      height: 100vh;
      overflow: hidden;
      background:
        radial-gradient(660px circle at 10% 10%, rgba(34, 211, 238, 0.24), transparent 58%),
        radial-gradient(580px circle at 90% 14%, rgba(59, 130, 246, 0.26), transparent 60%),
        radial-gradient(720px circle at 62% 90%, rgba(14, 165, 233, 0.20), transparent 62%),
        radial-gradient(500px circle at 20% 85%, rgba(99, 102, 241, 0.16), transparent 60%),
        var(--bg-base);
      color: var(--text-main);
      font-family: "Segoe UI Variable", "Segoe UI", -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif;
      font-size: 13px;
      -webkit-font-smoothing: antialiased;
      user-select: none;
    }

    input, select, button { font-family: inherit; }
    input, textarea { user-select: text; }

    .app-shell {
      width: 100%;
      height: 100vh;
      padding: 14px 16px;
      display: flex;
      flex-direction: column;
      gap: 12px;
      overflow: hidden;
    }

    .glass-panel {
      background: linear-gradient(155deg, rgba(255, 255, 255, 0.088), rgba(255, 255, 255, 0.028));
      backdrop-filter: blur(22px) saturate(155%);
      -webkit-backdrop-filter: blur(22px) saturate(155%);
      border: 1px solid rgba(255, 255, 255, 0.13);
      box-shadow: 0 12px 34px rgba(0, 0, 0, 0.26), inset 0 1px 0 rgba(255, 255, 255, 0.22);
    }

    .glass-card {
      background: linear-gradient(160deg, rgba(255, 255, 255, 0.072), rgba(255, 255, 255, 0.022));
      border: 1px solid rgba(255, 255, 255, 0.10);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.16);
      border-radius: 16px;
      position: relative;
      overflow: hidden;
      flex-shrink: 0;
      transition: background 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
    }

    .glass-card:hover {
      background: linear-gradient(160deg, rgba(255, 255, 255, 0.115), rgba(255, 255, 255, 0.04));
      border-color: rgba(125, 211, 252, 0.34);
    }

    .glass-card.is-running {
      background: linear-gradient(145deg, rgba(16, 185, 129, 0.18), rgba(34, 211, 238, 0.14) 55%, rgba(255, 255, 255, 0.08));
      border-color: rgba(52, 211, 153, 0.48);
      box-shadow: 0 10px 28px rgba(16, 185, 129, 0.15), inset 0 1px 0 rgba(255, 255, 255, 0.34);
    }

    .glass-card.is-running:hover {
      background: linear-gradient(145deg, rgba(16, 185, 129, 0.24), rgba(34, 211, 238, 0.18) 55%, rgba(255, 255, 255, 0.10));
      border-color: rgba(110, 231, 183, 0.65);
    }

    .glass-card.is-expanded {
      background: linear-gradient(150deg, rgba(34, 211, 238, 0.16), rgba(37, 99, 235, 0.12));
      border-color: rgba(56, 189, 248, 0.62);
      box-shadow: 0 12px 32px rgba(14, 165, 233, 0.20), inset 0 1px 0 rgba(255, 255, 255, 0.36);
    }

    .glass-card.is-running.is-expanded {
      background: linear-gradient(145deg, rgba(16, 185, 129, 0.23), rgba(34, 211, 238, 0.18) 55%, rgba(37, 99, 235, 0.14));
      border-color: rgba(52, 211, 153, 0.72);
    }

    .running-bar {
      position: absolute;
      left: 0;
      top: 10px;
      bottom: 10px;
      width: 4px;
      border-radius: 0 4px 4px 0;
      background: var(--emerald);
      box-shadow: 0 0 12px var(--emerald);
    }

    .glass-drawer {
      background: linear-gradient(165deg, rgba(7, 13, 25, 0.50), rgba(10, 18, 34, 0.66));
      border-top: 1px solid rgba(255, 255, 255, 0.10);
      padding: 14px 16px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }

    .glass-pill {
      background: rgba(255, 255, 255, 0.075);
      border: 1px solid rgba(255, 255, 255, 0.13);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.18);
      color: var(--text-soft);
      border-radius: 999px;
      padding: 6px 12px;
      font-size: 12px;
      cursor: pointer;
      transition: all 0.16s ease;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      white-space: nowrap;
    }

    .glass-pill:hover:not(:disabled) {
      background: rgba(255, 255, 255, 0.15);
      border-color: rgba(125, 211, 252, 0.48);
      color: #ffffff;
    }

    .glass-pill:disabled { opacity: 0.45; cursor: not-allowed; }

    .glass-pill.is-active {
      background: linear-gradient(135deg, rgba(34, 211, 238, 0.34), rgba(37, 99, 235, 0.38));
      border-color: rgba(103, 232, 249, 0.72);
      color: #ffffff;
      box-shadow: 0 4px 14px rgba(34, 211, 238, 0.25), inset 0 1px 0 rgba(255, 255, 255, 0.35);
    }

    .glass-btn-primary {
      background: linear-gradient(135deg, rgba(14, 165, 233, 0.94), rgba(37, 99, 235, 0.94));
      border: 1px solid rgba(186, 230, 253, 0.58);
      box-shadow: 0 8px 22px rgba(14, 165, 233, 0.34), inset 0 1px 0 rgba(255, 255, 255, 0.45);
      color: #ffffff;
      border-radius: 999px;
      padding: 7px 16px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      transition: all 0.16s ease;
      white-space: nowrap;
    }

    .glass-btn-primary:hover:not(:disabled) { filter: brightness(1.1); transform: translateY(-1px); }
    .glass-btn-primary:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }

    .glass-btn-start {
      background: linear-gradient(135deg, rgba(16, 185, 129, 0.30), rgba(6, 182, 212, 0.30));
      border: 1px solid rgba(52, 211, 153, 0.58);
      color: #6ee7b7;
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.26);
      border-radius: 12px;
      width: 36px;
      height: 36px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      transition: all 0.15s ease;
    }

    .glass-btn-start:hover:not(:disabled) {
      background: linear-gradient(135deg, rgba(16, 185, 129, 0.52), rgba(6, 182, 212, 0.46));
      color: #ffffff;
      transform: scale(1.05);
    }

    .glass-btn-stop {
      background: linear-gradient(145deg, rgba(244, 63, 94, 0.28), rgba(190, 18, 60, 0.22));
      border: 1px solid rgba(251, 113, 133, 0.54);
      color: #fda4af;
      box-shadow: inset 0 1px 0 rgba(255, 228, 230, 0.24);
      border-radius: 12px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 5px;
      transition: all 0.15s ease;
    }

    .glass-btn-stop:hover:not(:disabled) {
      background: linear-gradient(145deg, rgba(244, 63, 94, 0.48), rgba(190, 18, 60, 0.36));
      color: #ffffff;
    }

    .glass-btn-stop.icon-btn { width: 36px; height: 36px; }
    .glass-btn-stop.pill-btn { border-radius: 999px; padding: 6px 12px; font-size: 12px; }
    .glass-btn-start:disabled, .glass-btn-stop:disabled { opacity: 0.45; cursor: not-allowed; transform: none; }

    .glass-input {
      background: rgba(7, 13, 25, 0.60);
      border: 1px solid rgba(255, 255, 255, 0.14);
      box-shadow: inset 0 2px 5px rgba(0, 0, 0, 0.35);
      color: #f8fafc;
      border-radius: 11px;
      padding: 7px 11px;
      font-size: 12.5px;
      outline: none;
      transition: border-color 0.16s ease;
    }

    .glass-input:focus { border-color: rgba(56, 189, 248, 0.76); }
    .glass-input:disabled { opacity: 0.55; cursor: not-allowed; }
    .glass-input option { background: #0f172a; color: #f8fafc; }

    .toggle-track {
      width: 40px;
      height: 22px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.13);
      border: 1px solid rgba(255, 255, 255, 0.18);
      position: relative;
      transition: all 0.2s ease;
      cursor: pointer;
      flex-shrink: 0;
      padding: 0;
    }

    .toggle-track.is-on {
      background: linear-gradient(135deg, #22d3ee, #2563eb);
      border-color: rgba(186, 230, 253, 0.65);
      box-shadow: 0 0 14px rgba(34, 211, 238, 0.45);
    }

    .toggle-track:disabled { opacity: 0.45; cursor: not-allowed; }

    .toggle-thumb {
      width: 16px;
      height: 16px;
      border-radius: 999px;
      background: #ffffff;
      box-shadow: 0 2px 6px rgba(0, 0, 0, 0.35);
      position: absolute;
      top: 2px;
      left: 2px;
      transition: transform 0.2s ease;
    }

    .toggle-track.is-on .toggle-thumb { transform: translateX(18px); }

    /* Header */
    .header-bar {
      border-radius: 18px;
      padding: 10px 16px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-shrink: 0;
    }

    .brand-group { display: flex; align-items: center; gap: 11px; min-width: 0; }
    .brand-logo {
      width: 38px;
      height: 38px;
      border-radius: 11px;
      display: flex;
      align-items: center;
      justify-content: center;
      overflow: hidden;
      flex-shrink: 0;
      box-shadow: 0 6px 18px rgba(34, 211, 238, 0.30);
    }
    .brand-logo img {
      width: 100%;
      height: 100%;
      object-fit: contain;
      display: block;
    }
    .brand-title { font-size: 16px; font-weight: 700; letter-spacing: -0.01em; color: #ffffff; }
    .badge-free {
      font-size: 10.5px;
      padding: 2px 8px;
      border-radius: 999px;
      background: rgba(52, 211, 153, 0.16);
      border: 1px solid rgba(52, 211, 153, 0.38);
      color: #6ee7b7;
      font-weight: 600;
    }
    .brand-sub { font-size: 12px; color: rgba(203, 213, 225, 0.78); }
    .header-actions { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }

    /* Notice & Progress Banner */
    .banner-strip {
      border-radius: 14px;
      padding: 9px 14px;
      display: none;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-shrink: 0;
      font-size: 12.5px;
    }
    .banner-strip.is-visible { display: flex; }
    .banner-strip.is-error {
      background: linear-gradient(135deg, rgba(239, 68, 68, 0.18), rgba(185, 28, 28, 0.14)) !important;
      border-color: rgba(248, 113, 113, 0.52) !important;
    }
    .banner-strip.is-error #bannerTitle { color: #fecaca !important; }
    .banner-strip.is-error #bannerDetail { color: #fca5a5 !important; }
    .drawer-status-line.is-error {
      color: #fca5a5 !important;
      font-weight: 600;
      padding: 6px 10px;
      border-radius: 10px;
      background: rgba(239, 68, 68, 0.15);
      border: 1px solid rgba(248, 113, 113, 0.44);
    }
    .field-hint.is-error { color: #f87171 !important; font-weight: 600; }
    .banner-progress-wrap {
      flex: 1;
      display: flex;
      flex-direction: column;
      gap: 5px;
      min-width: 0;
    }
    .progress-rail {
      width: 100%;
      height: 6px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.10);
      overflow: hidden;
    }
    .progress-fill {
      height: 100%;
      width: 0%;
      border-radius: 999px;
      background: linear-gradient(90deg, #22d3ee, #3b82f6);
      transition: width 0.25s ease;
    }

    /* Full-height 2-slide stage (adapts cleanly to window resize, zero vỡ size) */
    .slide-viewport {
      flex: 1;
      min-height: 0;
      width: 100%;
      overflow: hidden;
      position: relative;
    }

    .slide-track {
      display: flex;
      width: 200%;
      height: 100%;
      transition: transform 0.42s cubic-bezier(0.22, 1, 0.36, 1);
      will-change: transform;
    }

    .slide-track.show-create { transform: translateX(-50%); }

    .slide-page {
      width: 50%;
      height: 100%;
      flex-shrink: 0;
      display: flex;
      flex-direction: column;
      gap: 10px;
      min-height: 0;
    }

    /* Toolbar */
    .toolbar {
      border-radius: 16px;
      padding: 9px 14px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
      flex-shrink: 0;
    }
    .toolbar-left { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
    .count-label { font-size: 13.5px; font-weight: 600; color: #ffffff; }
    .count-running { color: #6ee7b7; font-weight: 500; }
    .filter-group { display: flex; align-items: center; gap: 5px; }
    .search-wrap { position: relative; flex: 1; max-width: 300px; min-width: 180px; }
    .search-wrap svg {
      position: absolute;
      left: 11px;
      top: 50%;
      transform: translateY(-50%);
      width: 14px;
      height: 14px;
      color: var(--text-muted);
      pointer-events: none;
    }
    .search-input {
      width: 100%;
      border-radius: 999px;
      padding: 6px 12px 6px 32px;
      font-size: 12px;
    }

    /* Machine List Box */
    .list-shell {
      border-radius: 20px;
      flex: 1;
      min-height: 0;
      display: flex;
      flex-direction: column;
      overflow: hidden;
      padding: 10px 12px;
      gap: 8px;
    }

    .list-header {
      display: grid;
      grid-template-columns: 4fr 2fr 2fr 1.1fr 1.1fr 1.4fr;
      align-items: center;
      gap: 10px;
      padding: 4px 14px;
      font-size: 11px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: rgba(103, 232, 249, 0.85);
      flex-shrink: 0;
    }

    .machine-scroll {
      flex: 1;
      min-height: 0;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 8px;
      padding-right: 4px;
    }

    .machine-row {
      display: grid;
      grid-template-columns: 4fr 2fr 2fr 1.1fr 1.1fr 1.4fr;
      align-items: center;
      gap: 10px;
      padding: 11px 14px;
      cursor: pointer;
    }

    .cell-device { display: flex; align-items: center; gap: 11px; min-width: 0; }
    .dev-icon {
      width: 38px;
      height: 38px;
      border-radius: 12px;
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
      background: rgba(255, 255, 255, 0.075);
      border: 1px solid rgba(255, 255, 255, 0.14);
      color: #a5f3fc;
    }
    .dev-icon.is-running {
      color: #a7f3d0;
      border-color: rgba(110, 231, 183, 0.62);
      background: rgba(16, 185, 129, 0.22);
      box-shadow: 0 0 14px rgba(52, 211, 153, 0.28);
    }
    .dev-name { font-size: 13.5px; font-weight: 600; color: #ffffff; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .dev-model { font-size: 11.5px; color: var(--text-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-top: 2px; }
    .glass-card.is-running .dev-model { color: rgba(226, 232, 240, 0.85); }

    .cell-android { font-size: 12px; }
    .cell-android .sub { font-size: 11px; color: var(--text-muted); margin-top: 2px; }
    .glass-card.is-running .cell-android .sub { color: rgba(226, 232, 240, 0.78); }

    .cell-badges { display: flex; flex-wrap: wrap; gap: 4px; align-items: center; }
    .chip {
      font-size: 10.5px;
      padding: 2px 7px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.08);
      border: 1px solid rgba(255, 255, 255, 0.13);
      color: #e2e8f0;
    }
    .chip-root { background: rgba(251, 191, 36, 0.18); border-color: rgba(252, 211, 77, 0.42); color: #fde68a; border-radius: 6px; }
    .chip-proxy { background: rgba(34, 211, 238, 0.18); border-color: rgba(103, 232, 249, 0.42); color: #a5f3fc; border-radius: 6px; }
    .chip-ram { background: rgba(56, 189, 248, 0.16); border-color: rgba(56, 189, 248, 0.42); color: #bae6fd; border-radius: 6px; }
    .chip-eco { background: rgba(16, 185, 129, 0.22); border-color: rgba(52, 211, 153, 0.48); color: #6ee7b7; border-radius: 6px; }
    .chip-km { background: rgba(168, 85, 247, 0.22); border-color: rgba(192, 132, 252, 0.48); color: #e9d5ff; border-radius: 6px; }
    .chip-ontop { background: rgba(245, 158, 11, 0.22); border-color: rgba(251, 191, 36, 0.52); color: #fde68a; border-radius: 6px; }

    .cell-disk { text-align: right; font-size: 12px; }
    .cell-disk .used { color: #f8fafc; font-weight: 600; }
    .cell-disk .cap { font-size: 10.5px; color: var(--text-muted); }

    .cell-status { text-align: center; }
    .status-on {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      font-size: 11px;
      padding: 3px 9px;
      border-radius: 999px;
      background: rgba(52, 211, 153, 0.18);
      border: 1px solid rgba(52, 211, 153, 0.44);
      color: #6ee7b7;
      font-weight: 600;
    }
    .status-busy {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      font-size: 11px;
      padding: 3px 9px;
      border-radius: 999px;
      background: rgba(56, 189, 248, 0.18);
      border: 1px solid rgba(56, 189, 248, 0.42);
      color: #7dd3fc;
      font-weight: 600;
    }
    .status-off { font-size: 12px; color: var(--text-muted); }

    .cell-actions { display: flex; align-items: center; justify-content: flex-end; gap: 7px; }
    .btn-dots {
      width: 36px;
      height: 36px;
      border-radius: 12px;
      padding: 0;
    }

    /* Accordion Drawer — 1/4 Left Controls | 3/4 Right Info */
    .drawer-split {
      display: grid;
      grid-template-columns: minmax(225px, 1fr) minmax(0, 3fr);
      gap: 14px;
      align-items: start;
    }
    .drawer-left-col {
      display: flex;
      flex-direction: column;
      gap: 9px;
      min-width: 0;
    }
    .drawer-left-card {
      display: flex;
      flex-direction: column;
      gap: 7px;
      padding: 9px 10px;
      border-radius: 13px;
      background: rgba(255, 255, 255, 0.035);
      border: 1px solid rgba(255, 255, 255, 0.09);
      min-width: 0;
    }
    .drawer-actions-left { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; }
    .drawer-actions-left .glass-pill { padding: 4px 8px; font-size: 11px; }
    .drawer-delete-row {
      padding-top: 7px;
      margin-top: 2px;
      border-top: 1px solid rgba(255, 255, 255, 0.08);
      display: flex;
      justify-content: flex-end;
    }
    .quick-bar-grid {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 5px;
    }
    .quick-btn { min-width: 30px; padding: 4px 8px; font-size: 11px; }

    .drawer-right-col {
      display: flex;
      flex-direction: column;
      gap: 11px;
      min-width: 0;
      border-left: 1px solid rgba(255, 255, 255, 0.10);
      padding-left: 14px;
    }
    .drawer-notice-box {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      flex-wrap: wrap;
      padding: 9px 13px;
      border-radius: 13px;
      background: linear-gradient(135deg, rgba(14, 165, 233, 0.12), rgba(30, 58, 138, 0.14));
      border: 1px solid rgba(56, 189, 248, 0.28);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
    }
    .drawer-notice-box.is-error {
      background: linear-gradient(135deg, rgba(239, 68, 68, 0.16), rgba(127, 29, 29, 0.22));
      border-color: rgba(248, 113, 113, 0.48);
    }
    .drawer-notice-main {
      display: flex;
      align-items: center;
      gap: 8px;
      min-width: 0;
      font-size: 12px;
      color: #e0f2fe;
      line-height: 1.4;
    }
    .drawer-notice-box.is-error .drawer-notice-main { color: #fecaca; }
    .drawer-notice-dot {
      width: 8px;
      height: 8px;
      border-radius: 999px;
      background: #38bdf8;
      box-shadow: 0 0 8px rgba(56, 189, 248, 0.8);
      flex-shrink: 0;
    }
    .drawer-notice-dot.is-running {
      background: #34d399;
      box-shadow: 0 0 8px rgba(52, 211, 153, 0.85);
    }
    .drawer-notice-box.is-error .drawer-notice-dot {
      background: #f87171;
      box-shadow: 0 0 8px rgba(248, 113, 113, 0.85);
    }
    .drawer-notice-pill {
      font-size: 11px;
      font-weight: 600;
      padding: 3px 10px;
      border-radius: 999px;
      background: rgba(16, 185, 129, 0.18);
      border: 1px solid rgba(52, 211, 153, 0.42);
      color: #6ee7b7;
    }
    .drawer-notice-pill.is-error {
      background: rgba(239, 68, 68, 0.18);
      border-color: rgba(248, 113, 113, 0.45);
      color: #fca5a5;
    }
    .drawer-status-line { font-size: 11.5px; color: #7dd3fc; }
    .vd-inline-link {
      color: #7dd3fc;
      text-decoration: underline;
      text-underline-offset: 2px;
      font-weight: 600;
      cursor: pointer;
    }
    .vd-inline-link:hover { color: #ffffff; }

    .settings-grid {
      display: grid;
      grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
      gap: 16px;
    }
    .settings-col { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
    .settings-col > .field-block > select.glass-input { width: 100%; min-width: 0; text-overflow: ellipsis; }
    .settings-col.right-col { border-left: 1px solid rgba(255, 255, 255, 0.10); padding-left: 16px; }
    .col-heading {
      font-size: 11px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: rgba(103, 232, 249, 0.92);
    }
    .field-block { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
    .field-label { font-size: 12px; font-weight: 600; color: #e2e8f0; }
    .field-hint { font-size: 11px; color: var(--text-muted); margin: 0; line-height: 1.45; }
    .toggle-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
    .toggle-title { font-size: 12.5px; font-weight: 600; color: #ffffff; }
    .toggle-sub { font-size: 11px; color: var(--text-muted); margin-top: 2px; }
    .proxy-row { display: flex; gap: 6px; align-items: center; min-width: 0; width: 100%; }
    .proxy-row select, .proxy-row select.glass-input { width: 104px; flex: 0 0 104px; }
    .proxy-row input, .proxy-row input.glass-input { flex: 1 1 0; min-width: 0; width: 0; }
    .proxy-row button { flex-shrink: 0; white-space: nowrap; }

    /* Create Slide Page */
    .create-shell {
      border-radius: 20px;
      padding: 13px 16px;
      flex: 1;
      min-height: 0;
      display: flex;
      flex-direction: column;
      gap: 10px;
      position: relative;
      overflow: hidden;
    }
    .create-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding-bottom: 10px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.10);
      flex-shrink: 0;
    }
    .create-grid {
      display: grid;
      grid-template-columns: 7fr 5fr;
      gap: 16px;
      flex: 1;
      min-height: 0;
    }
    .create-left { display: flex; flex-direction: column; gap: 9px; min-height: 0; }
    .model-grid {
      flex: 1;
      min-height: 0;
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      grid-auto-rows: max-content;
      gap: 8px;
      overflow-y: auto;
      padding-right: 4px;
      align-content: start;
    }
    .model-item {
      text-align: left;
      padding: 10px 12px;
      min-height: 54px;
      border-radius: 12px;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      justify-content: center;
      gap: 3px;
      width: 100%;
    }
    .create-right {
      padding: 11px 13px;
      display: flex;
      flex-direction: column;
      gap: 7px;
      min-height: 0;
      overflow-y: auto;
    }
    .create-right .field-block { gap: 3px; }
    .create-right .field-label { font-size: 11.5px; }
    .create-right .glass-input { padding: 6px 10px; font-size: 12px; }
    .create-right .field-block > select.glass-input { width: 100%; min-width: 0; text-overflow: ellipsis; }
    .two-col { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 8px; }
    .two-col-api { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 0.75fr); gap: 8px; align-items: end; }
    .api-seg { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 6px; }
    .api-seg .glass-pill { border-radius: 11px; padding: 6px 8px; font-size: 12px; font-weight: 600; justify-content: center; }
    .api-seg .glass-pill.is-active.is-api36 {
      background: linear-gradient(135deg, rgba(16, 185, 129, 0.40), rgba(14, 165, 233, 0.42));
      border-color: rgba(110, 231, 183, 0.80);
      box-shadow: 0 4px 14px rgba(16, 185, 129, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.35);
    }
    .api-header-badge {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 2px 10px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 700;
      color: #ffffff;
      background: linear-gradient(135deg, rgba(34, 211, 238, 0.34), rgba(37, 99, 235, 0.40));
      border: 1px solid rgba(103, 232, 249, 0.75);
      box-shadow: 0 2px 10px rgba(34, 211, 238, 0.22);
    }
    .api-header-badge.is-api36 {
      background: linear-gradient(135deg, rgba(16, 185, 129, 0.42), rgba(14, 165, 233, 0.44));
      border-color: rgba(110, 231, 183, 0.80);
      box-shadow: 0 2px 10px rgba(16, 185, 129, 0.26);
    }
    .mini-toggle {
      padding: 6px 10px;
      border-radius: 11px;
      background: rgba(255, 255, 255, 0.06);
      border: 1px solid rgba(255, 255, 255, 0.12);
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 12px;
    }

    /* Footer */
    .footer-bar {
      border-radius: 14px;
      padding: 8px 15px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      font-size: 11.5px;
      color: rgba(203, 213, 225, 0.85);
      flex-shrink: 0;
    }
    .donate-pill-link {
      color: #fde68a;
      background: rgba(251, 191, 36, 0.12);
      border: 1px solid rgba(251, 191, 36, 0.28);
      border-radius: 999px;
      padding: 2px 9px;
      font-size: 11.5px;
      font-weight: 600;
      text-decoration: none;
      display: inline-flex;
      align-items: center;
      gap: 4px;
      transition: all 0.15s ease;
    }
    .donate-pill-link:hover {
      background: rgba(251, 191, 36, 0.24);
      border-color: rgba(251, 191, 36, 0.55);
      color: #fff;
    }
    .donate-modal-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
      margin-top: 4px;
    }
    .donate-card-mini {
      background: rgba(255, 255, 255, 0.045);
      border: 1px solid rgba(255, 255, 255, 0.11);
      border-radius: 14px;
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .donate-card-mini h4 {
      margin: 0;
      font-size: 13px;
      color: #fff;
      font-weight: 700;
    }
    .donate-preset-row {
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
    }
    .donate-preset {
      cursor: pointer;
      border: 1px solid rgba(255, 255, 255, 0.14);
      background: rgba(255, 255, 255, 0.05);
      color: #cbd5e1;
      border-radius: 999px;
      padding: 3px 8px;
      font-size: 11px;
      font-weight: 600;
    }
    .donate-preset.is-active {
      background: rgba(14, 165, 233, 0.28);
      border-color: rgba(125, 211, 252, 0.65);
      color: #fff;
    }
    .donate-qr-wrap {
      background: #fff;
      border-radius: 12px;
      padding: 8px;
      width: 176px;
      margin: 2px auto;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .donate-qr-wrap img {
      width: 100%;
      height: auto;
      display: block;
      border-radius: 6px;
    }
    .donate-pp-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 7px;
      margin-top: 2px;
    }
    .donate-pp-btn {
      cursor: pointer;
      border: 1px solid rgba(251, 191, 36, 0.28);
      background: rgba(251, 191, 36, 0.09);
      color: #fde68a;
      border-radius: 10px;
      padding: 9px 6px;
      font-size: 13px;
      font-weight: 700;
      text-align: center;
    }
    .donate-pp-btn:hover {
      background: rgba(251, 191, 36, 0.20);
      color: #fff;
    }
    .donate-pp-primary {
      cursor: pointer;
      border: none;
      border-radius: 10px;
      padding: 9px 10px;
      font-size: 12.5px;
      font-weight: 700;
      color: #0b1220;
      background: linear-gradient(135deg, #fbbf24, #f59e0b);
      width: 100%;
    }
    .donate-pp-primary:hover {
      filter: brightness(1.06);
    }

    /* Inline Uninstall Apps Panel inside Drawer Right Column */
    .uninstall-inline-box {
      border-radius: 14px;
      padding: 12px 14px;
      margin-bottom: 12px;
      background: linear-gradient(155deg, rgba(251, 113, 133, 0.08), rgba(15, 23, 42, 0.56));
      border: 1px solid rgba(251, 113, 133, 0.32);
      display: flex;
      flex-direction: column;
      gap: 9px;
      animation: panelSlideDown 0.16s ease-out;
    }
    @keyframes panelSlideDown {
      from { opacity: 0; transform: translateY(-6px); }
      to { opacity: 1; transform: translateY(0); }
    }
    .uninstall-inline-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
    }
    .uninstall-inline-title {
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      color: #fda4af;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .uninstall-inline-list {
      max-height: 220px;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 3px;
      padding-right: 4px;
    }
    .uninstall-inline-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding: 6px 8px;
      border-radius: 10px;
      background: rgba(255, 255, 255, 0.035);
      border: 1px solid rgba(255, 255, 255, 0.06);
      font-size: 12px;
    }
    .uninstall-inline-row:hover {
      background: rgba(255, 255, 255, 0.065);
    }
    .uninstall-inline-foot {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      flex-wrap: wrap;
      padding-top: 8px;
      border-top: 1px solid rgba(255, 255, 255, 0.08);
    }

    /* Modal Dialog (Rename / Delete / Update) */
    .modal-backdrop {
      position: fixed;
      inset: 0;
      z-index: 90;
      background: rgba(5, 9, 18, 0.72);
      backdrop-filter: blur(8px);
      display: none;
      align-items: center;
      justify-content: center;
      padding: 16px;
    }
    .modal-backdrop.is-open { display: flex; }
    .modal-box {
      width: 100%;
      max-width: 440px;
      border-radius: 22px;
      padding: 20px;
      background: linear-gradient(150deg, rgba(19, 30, 50, 0.96), rgba(10, 17, 31, 0.98));
      border: 1px solid rgba(255, 255, 255, 0.18);
      box-shadow: 0 24px 64px rgba(0, 0, 0, 0.72), inset 0 1px 0 rgba(255, 255, 255, 0.24);
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .modal-title { font-size: 16px; font-weight: 700; color: #ffffff; margin: 0; }
    .modal-desc { font-size: 12.5px; color: var(--text-soft); margin: 0; line-height: 1.5; white-space: pre-line; }
    .modal-actions { display: flex; justify-content: flex-end; gap: 8px; flex-wrap: wrap; }
    .modal-box.is-wide { max-width: 600px; }
    .modal-body-slot { display: none; flex-direction: column; gap: 10px; max-height: 55vh; overflow-y: auto; }
    .modal-body-slot.is-visible { display: flex; }
    .v20-select-lang { padding: 2px 8px; font-size: 11px; border-radius: 999px; width: auto !important; min-width: 72px; cursor: pointer; }
    .batch-bar {
      display: none;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
      padding: 7px 12px;
      background: linear-gradient(135deg, rgba(14, 165, 233, 0.20), rgba(30, 58, 138, 0.24));
      border-color: rgba(56, 189, 248, 0.45);
    }
    .batch-bar.is-visible { display: flex; }
    .batch-actions-row { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
    .batch-actions-row .glass-pill { padding: 4px 9px; font-size: 11px; }
    .row-chk {
      width: 15px; height: 15px; accent-color: #38bdf8; cursor: pointer; flex-shrink: 0;
    }
    .tag-pill {
      font-size: 10px; padding: 2px 7px; border-radius: 999px;
      background: rgba(168, 85, 247, 0.16); border: 1px solid rgba(192, 132, 252, 0.40); color: #e9d5ff;
    }
    .drop-zone {
      border: 1.4px dashed rgba(56, 189, 248, 0.42);
      border-radius: 11px;
      padding: 8px 10px;
      text-align: center;
      font-size: 11px;
      color: #93c5fd;
      background: rgba(14, 165, 233, 0.06);
      cursor: pointer;
      transition: all 0.15s ease;
    }
    .drop-zone:hover, .drop-zone.is-dragover {
      border-color: #38bdf8;
      background: rgba(14, 165, 233, 0.16);
      color: #ffffff;
    }
    .sync-warn-box {
      padding: 10px 12px;
      border-radius: 12px;
      background: rgba(239, 68, 68, 0.16);
      border: 1px solid rgba(248, 113, 113, 0.55);
      color: #fecaca;
      font-size: 12px;
      line-height: 1.45;
    }
    .check-list { display: flex; flex-direction: column; gap: 6px; max-height: 180px; overflow-y: auto; padding: 8px; border-radius: 12px; background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.09); }
    .check-item { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 12px; color: #e2e8f0; cursor: pointer; }
    .code-box { font-family: Consolas, monospace; font-size: 11px; background: rgba(2, 6, 23, 0.72); border: 1px solid rgba(125,211,252,0.28); border-radius: 10px; padding: 10px; color: #bae6fd; white-space: pre-wrap; word-break: break-all; }

    /* Scrollbars */
    ::-webkit-scrollbar { width: 6px; height: 6px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: rgba(255, 255, 255, 0.17); border-radius: 999px; }
    ::-webkit-scrollbar-thumb:hover { background: rgba(125, 211, 252, 0.42); }
  </style>
</head>
<body>
  <div class="app-shell">

    <!-- TOP FLOATING GLASS HEADER -->
    <header class="glass-panel header-bar">
      <div class="brand-group">
        <div class="brand-logo">__BRAND_LOGO_HTML__</div>
        <div style="display:flex;flex-direction:column;gap:2px;min-width:0;">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <span class="brand-title">VietDroid</span>
            <span id="headerVersionPill" class="chip" style="color:#a5f3fc;border-color:rgba(103,232,249,0.42);background:rgba(34,211,238,0.14);font-weight:600;">v__APP_VERSION__</span>
            <span class="badge-free">FREE FOREVER</span>
          </div>
          <span class="brand-sub">Android 14 &amp; 16 · CH Play · Tablet · TV</span>
        </div>
      </div>

      <div class="header-actions">
        <button id="btnToggleSlide" class="glass-btn-primary">
          <span id="btnSlideIcon" style="font-size:15px;line-height:1;">+</span>
          <span id="btnSlideLabel">Tạo máy mới</span>
        </button>
        <button id="btnImportBackup" class="glass-pill" style="color:#a7f3d0;border-color:rgba(52,211,153,0.38);" title="Khôi phục máy ảo từ tệp sao lưu .vdbak (giữ nguyên app, tài khoản &amp; IMEI)">📥 Nhập máy</button>
        <button id="btnArrangeWindows" class="glass-pill" style="color:#bae6fd;" title="Sắp xếp toàn bộ máy đang chạy thành lưới 1 nút bấm (Shift+Click để xếp bậc thang)">⊞ Sắp xếp</button>
        <button id="btnPickSdk" class="glass-pill" title="Chọn thư mục Android SDK">SDK</button>
        <button id="btnOpenLog" class="glass-pill" title="Mở nhật ký của máy đang chọn">Nhật ký</button>
        <button id="btnOpenGuide" class="glass-pill" title="Mở hướng dẫn sử dụng">Hướng dẫn</button>
        <button id="btnCheckUpdate" class="glass-pill" style="color:#a5f3fc;" title="Kiểm tra phiên bản mới">Cập nhật</button>
      </div>
    </header>

    <!-- LIVE NOTICE / SDK DOWNLOAD PROGRESS BANNER -->
    <div id="bannerStrip" class="glass-panel banner-strip">
      <div class="banner-progress-wrap">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;">
          <span id="bannerTitle" style="font-weight:600;color:#ffffff;"></span>
          <span id="bannerPercent" style="font-size:11.5px;color:#7dd3fc;"></span>
        </div>
        <span id="bannerDetail" style="font-size:11.5px;color:#cbd5e1;"></span>
        <div id="bannerProgressRail" class="progress-rail" style="display:none;">
          <div id="bannerProgressFill" class="progress-fill"></div>
        </div>
      </div>
      <div style="display:flex;align-items:center;gap:6px;flex-shrink:0;">
        <button id="btnBannerAction" class="glass-btn-primary" style="display:none;padding:5px 12px;font-size:12px;"></button>
        <button id="btnBannerClose" class="glass-pill" style="padding:4px 10px;">✕</button>
      </div>
    </div>

    <!-- FULL-HEIGHT 2-SLIDE STAGE -->
    <div class="slide-viewport">
      <div id="slideTrack" class="slide-track">

        <!-- SLIDE 1: FULL-WIDTH MACHINE LIST + INLINE ACCORDION -->
        <div class="slide-page">
          <div class="glass-panel toolbar">
            <div class="toolbar-left">
              <span id="deviceCountLabel" class="count-label">Đang tải danh sách máy…</span>
              <div class="filter-group" id="filterBar">
                <button data-filter="all" class="glass-pill is-active">Tất cả</button>
                <button data-filter="phone" class="glass-pill">Điện thoại</button>
                <button data-filter="tablet" class="glass-pill">Tablet</button>
                <button data-filter="tv" class="glass-pill">TV</button>
              </div>
              <div class="filter-group" id="tagFilterBar"></div>
            </div>
            <div class="search-wrap">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
              <input id="machineSearch" type="text" placeholder="Tìm nhanh tên máy hoặc dòng máy…" class="glass-input search-input">
            </div>
          </div>

          <!-- FLOATING BATCH ACTION BAR (SHOWN WHEN >= 1 MACHINE CHECKED) -->
          <div id="batchBar" class="glass-panel batch-bar">
            <label id="batchSelectAllWrap" style="display:inline-flex;align-items:center;gap:7px;cursor:pointer;flex-shrink:0;" title="Tích để chọn tất cả máy đang hiển thị / bỏ tích để bỏ chọn hết">
              <input id="batchSelectAll" type="checkbox" class="row-chk">
              <span id="batchCountLabel" style="font-size:12px;font-weight:700;color:#e0f2fe;"></span>
              <span id="batchSelectAllLabel" style="font-size:11px;color:#7dd3fc;font-weight:600;">(Chọn hết)</span>
            </label>
            <div class="batch-actions-row">
              <button id="btnBatchStart" class="glass-pill" style="color:#6ee7b7;">▶ Khởi động giãn cách</button>
              <button id="btnBatchStop" class="glass-pill" style="color:#fca5a5;">■ Dừng tất cả</button>
              <button id="btnBatchApk" class="glass-pill" style="color:#bae6fd;">↓ Cài APK hàng loạt</button>
              <button id="btnBatchRam" class="glass-pill">🧹 Dọn RAM</button>
              <button id="btnBatchProxy" class="glass-pill" style="color:#a5f3fc;">🌐 Dán Proxy hàng loạt</button>
              <button id="btnBatchTag" class="glass-pill" style="color:#e9d5ff;">🏷 Gắn nhãn</button>
              <button id="btnBatchClear" class="glass-pill">Bỏ chọn</button>
            </div>
          </div>

          <div class="glass-panel list-shell">
            <div class="list-header">
              <div id="colDevice">Thiết bị &amp; Tên máy</div>
              <div id="colAndroid">Android / Màn hình</div>
              <div id="colConfig">Cấu hình</div>
              <div id="colStorage" style="text-align:right;">Dung lượng</div>
              <div id="colStatus" style="text-align:center;">Trạng thái</div>
              <div id="colActions" style="text-align:right;padding-right:4px;">Chạy / Cấu hình</div>
            </div>
            <div id="machineList" class="machine-scroll"></div>
          </div>
        </div>

        <!-- SLIDE 2: FULL-WIDTH CREATE MACHINE STUDIO -->
        <div class="slide-page">
          <div class="glass-panel create-shell">
            <div class="create-head">
              <div style="display:flex;align-items:center;gap:12px;">
                <button id="btnCreateBack" class="glass-pill" style="color:#ffffff;">← Quay lại danh sách máy</button>
                <div>
                  <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
                    <span id="createTitleText" style="font-size:15px;font-weight:700;color:#ffffff;">Tạo máy ảo Android mới</span>
                    <span id="createHeaderApiBadge" class="api-header-badge">Phiên bản Android 14</span>
                  </div>
                  <div id="createSubText" style="font-size:11.5px;color:#cbd5e1;">Chọn dòng máy bên trái · Thiết lập phiên bản, ổ cứng, hiệu năng &amp; đồ họa bên phải</div>
                </div>
              </div>
              <span id="createCountBadge" class="glass-pill is-active" style="cursor:default;">122 dòng máy · Fake đầy đủ</span>
            </div>

            <div class="create-grid">
              <!-- Left: Category + Search + Scrollable Models -->
              <div class="create-left">
                <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
                  <span id="createStep1Lbl" class="col-heading">1. Loại thiết bị &amp; dòng máy</span>
                  <span id="createCatHint" style="font-size:11px;color:#6ee7b7;"></span>
                </div>
                <div class="filter-group" id="createCatRow"></div>
                <input id="modelSearch" type="text" placeholder="Tìm nhanh: Galaxy S25, Tab S9, Pixel, Xiaomi, Sony TV…" class="glass-input" style="width:100%;">
                <div id="createModelGrid" class="model-grid"></div>
              </div>

              <!-- Right: Initial Setup -->
              <div class="glass-card create-right">
                <div id="createStep2Lbl" class="col-heading">2. Thiết lập cấu hình ban đầu</div>

                <div class="field-block">
                  <label id="createNameLbl" class="field-label">Tên máy của bạn</label>
                  <input id="newMachineName" type="text" class="glass-input" placeholder="Ví dụ: Máy chính, Tab giải trí…">
                </div>

                <div class="two-col-api">
                  <div id="createApiWrap" class="field-block">
                    <label id="createApiLbl" class="field-label" style="color:#7dd3fc;">Phiên bản Android</label>
                    <div id="createApiSeg" class="api-seg">
                      <button id="btnApi34" data-api="34" type="button" class="glass-pill is-active">
                        <span>● Android 14</span>
                      </button>
                      <button id="btnApi36" data-api="36" type="button" class="glass-pill">
                        <span>○ Android 16</span>
                      </button>
                    </div>
                    <div id="createApiTvLocked" class="glass-pill is-active" style="display:none;border-radius:11px;padding:6px 10px;font-size:12px;font-weight:600;justify-content:center;cursor:default;">
                      <span>● Android 14 · TV</span>
                    </div>
                  </div>
                  <div class="field-block">
                    <label id="createStorageLbl" class="field-label">Ổ cứng (Bộ nhớ trong)</label>
                    <select id="newStorageGb" class="glass-input">
                      <option value="8">8 GB</option>
                      <option value="16" selected>16 GB (Khuyên dùng)</option>
                      <option value="32">32 GB</option>
                      <option value="64">64 GB</option>
                    </select>
                  </div>
                </div>
                <p id="createApiStatus" class="field-hint" style="display:none;margin-top:-3px;"></p>

                <div class="two-col">
                  <div class="field-block">
                    <label id="newProfileLabel" class="field-label">Hiệu năng</label>
                    <select id="newProfile" class="glass-input">
                      <option value="Treo nhiều máy">Treo nhiều máy · 20 FPS · 3GB</option>
                      <option value="Siêu nhẹ">Siêu nhẹ · 2C · 2GB</option>
                      <option value="Mượt" selected>Mượt · 4C · 3GB</option>
                      <option value="Chơi game">Chơi game · 6C · 4GB</option>
                      <option value="Tối đa">Tối đa (tới 8C · 12GB)</option>
                    </select>
                  </div>
                  <div class="field-block">
                    <label id="newGraphicsLbl" class="field-label">Đồ họa</label>
                    <select id="newGraphics" class="glass-input">
                      <option value="GPU của máy" selected>GPU của máy (OpenGL ổn định)</option>
                      <option value="GPU của máy (Vulkan)">GPU của máy (Vulkan — Game 3D)</option>
                      <option value="Tự động">Tự động</option>
                      <option value="Phần mềm ổn định (SwANGLE - CPU)">Phần mềm ổn định (SwANGLE - CPU)</option>
                      <option value="Kết xuất bằng CPU">Kết xuất bằng CPU (SwiftShader)</option>
                    </select>
                  </div>
                </div>
                <p id="createConfigHint" class="field-hint" style="margin-top:-3px;"></p>

                <div class="two-col">
                  <div class="mini-toggle">
                    <span id="createAudioLbl">Âm thanh</span>
                    <button id="newToggleAudio" type="button" class="toggle-track is-on"><span class="toggle-thumb"></span></button>
                  </div>
                  <div id="newRootWrap" class="mini-toggle">
                    <span id="newRootLabel">Bật Root sẵn</span>
                    <button id="newToggleRoot" type="button" class="toggle-track"><span class="toggle-thumb"></span></button>
                  </div>
                  <div id="newTvRemoteNote" class="mini-toggle" style="display:none;color:#7dd3fc;font-size:11px;justify-content:flex-start;gap:6px;">
                    <span>🎮 TV: ↑ ↓ ← → · Enter · Esc</span>
                  </div>
                </div>

                <div class="field-block">
                  <label id="createProxyLbl" class="field-label">Proxy riêng (tùy chọn)</label>
                  <div class="proxy-row">
                    <select id="newProxyMode" class="glass-input">
                      <option value="none">Không dùng</option>
                      <option value="http">HTTP</option>
                      <option value="socks5">SOCKS5</option>
                    </select>
                    <input id="newProxyAddr" type="text" placeholder="host:port hoặc host:port:user:pass" class="glass-input">
                  </div>
                </div>

                <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:5px 9px;border-radius:10px;background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.09);">
                  <div style="min-width:0;display:flex;align-items:center;gap:6px;font-size:11.5px;">
                    <span id="createLocLbl" style="color:#cbd5e1;font-weight:600;flex-shrink:0;">Nơi lưu:</span>
                    <span id="createLocText" style="color:#94a3b8;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"></span>
                  </div>
                  <button id="btnPickCreateLoc" class="glass-pill" style="padding:3px 9px;font-size:11px;flex-shrink:0;">Đổi</button>
                </div>

                <div style="margin-top:auto;padding-top:8px;border-top:1px solid rgba(255,255,255,0.10);display:flex;flex-direction:column;gap:7px;">
                  <div style="display:flex;align-items:center;justify-content:space-between;font-size:12px;">
                    <span id="createPickedLbl" style="color:#94a3b8;">Dòng máy chọn:</span>
                    <span id="pickedModelSummary" style="color:#7dd3fc;font-weight:600;max-width:210px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"></span>
                  </div>
                  <div style="display:flex;gap:8px;">
                    <button id="btnCancelCreate" class="glass-pill" style="padding:7px 14px;">Hủy</button>
                    <button id="btnConfirmCreate" class="glass-btn-primary" style="flex:1;padding:7px 14px;">✓ Tạo máy ngay</button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

      </div>
    </div>

    <!-- BOTTOM GLASS STATUS BAR -->
    <footer class="glass-panel footer-bar">
      <div style="display:flex;align-items:center;gap:12px;min-width:0;">
        <span><span id="footerDiskLbl">Dung lượng máy ảo:</span> <strong id="totalDisk" style="color:#ffffff;">0 GB</strong></span>
        <span style="opacity:0.4;">|</span>
        <span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">SDK: <span id="sdkPathLabel" style="color:#a5f3fc;"></span></span>
      </div>
      <div style="display:flex;align-items:center;gap:10px;flex-shrink:0;">
        <a id="linkWebsite" href="#" style="color:#7dd3fc;text-decoration:none;font-weight:600;display:inline-flex;align-items:center;gap:4px;" title="Mở trang chủ vietdroid.com">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>
          <span>vietdroid.com</span>
        </a>
        <a id="linkDonate" href="#" class="donate-pill-link" title="Ủng hộ VietDroid (100% tự nguyện)">☕ Ủng hộ</a>
        <span style="opacity:0.35;">|</span>
        <span id="footerStatus" style="color:#6ee7b7;">● Sẵn sàng</span>
        <select id="langSelect" class="glass-input v20-select-lang" title="Ngôn ngữ / Language"></select>
        <span id="versionLabel" style="color:#94a3b8;">v__APP_VERSION__</span>
      </div>
    </footer>
  </div>

  <!-- MODAL FOR RENAME / DELETE / UPDATE -->
  <div id="modalBackdrop" class="modal-backdrop">
    <div class="modal-box" id="modalBox">
      <h3 id="modalTitle" class="modal-title"></h3>
      <p id="modalDesc" class="modal-desc"></p>
      <div id="modalBodySlot" class="modal-body-slot"></div>
      <input id="modalInput" type="text" class="glass-input" style="display:none;width:100%;">
      <div id="modalActions" class="modal-actions"></div>
    </div>
  </div>

  <script>
    const PROFILE_HINTS = {
      'Treo nhiều máy': '2 nhân CPU · 3 GB RAM · 20 FPS · Tắt âm — Giảm ~67% tải CPU để treo 2–6 acc AFK cả ngày mà không bị văng game.',
      'Siêu nhẹ': '2 nhân CPU · 2 GB RAM · 30 Hz — Tiết kiệm RAM tối đa, phù hợp máy tính yếu (RAM ≤ 8 GB) mở app cơ bản.',
      'Mượt': '4 nhân CPU · 3–4 GB RAM · 60 Hz — Mượt mà 60 FPS và ổn định cho đa số ứng dụng hằng ngày.',
      'Chơi game': '6 nhân CPU · 4 GB RAM · 60 Hz — Ưu tiên CPU cao & card rời, giữ FPS ổn định khi vào combat.',
      'Tối đa': 'Tối đa 8 nhân CPU · tới 12 GB RAM · 120 Hz — Đỉnh hiệu năng QEMU/WHPX cho PC mạnh chơi 1 máy.'
    };
    const TV_PROFILE_HINTS = {
      'Siêu nhẹ': 'TV HD 720p (1280×720) · 2 nhân · 2 GB RAM — Nhẹ máy, đủ xem YouTube, VTVgo, IPTV mượt.',
      'Mượt': 'TV Chuẩn HD 720p (1280×720 · 60 Hz) · 4 nhân · 3–4 GB RAM — Cân bằng mượt mà cho Android TV / Google TV.',
      'Chơi game': 'TV Full HD 1080p (1920×1080 · 60 Hz) · 6 nhân · 4 GB RAM — Sắc nét 1080p cho phim chất lượng cao.',
      'Tối đa': 'TV 4K / Độ phân giải gốc của dòng TV · tới 8 nhân / 12 GB RAM — Sắc nét cao nhất (cần máy tính khỏe).'
    };
    const TABLET_PROFILE_HINTS = {
      'Treo nhiều máy': 'Tablet Treo máy · 1024p · 20 FPS · 2 nhân · 3 GB RAM — Nhẹ CPU gấp 3 lần để treo nhiều Tablet AFK.',
      'Siêu nhẹ': 'Tablet ngang 1024p · 2 nhân · 2 GB RAM — Nhẹ máy, đọc báo/xem phim tiết kiệm RAM.',
      'Mượt': 'Tablet ngang 1280p · 4 nhân · 3–4 GB RAM · 60 Hz — Mượt mà, kích hoạt đủ giao diện chia 2 cột Tablet.',
      'Chơi game': 'Tablet Full HD 1920p · 6 nhân · 4 GB RAM · 60 Hz — Sắc nét, ưu tiên FPS cao cho game màn hình lớn.',
      'Tối đa': 'Độ phân giải gốc của Tablet · tới 8 nhân / 12 GB RAM · 120 Hz — Trải nghiệm đẹp và nhanh nhất.'
    };
    const PROFILE_OPTIONS_BY_KIND = {
      phone: [
        ['Treo nhiều máy', 'Treo nhiều máy · 20 FPS · 3 GB RAM (AFK)'],
        ['Siêu nhẹ', 'Siêu nhẹ · 2 nhân · 2 GB RAM'],
        ['Mượt', 'Mượt · 4 nhân · 3–4 GB RAM · 60 Hz'],
        ['Chơi game', 'Chơi game · 6 nhân · 4 GB RAM · 60 Hz'],
        ['Tối đa', 'Tối đa · tới 8 nhân / 12 GB RAM / 120 Hz']
      ],
      tablet: [
        ['Treo nhiều máy', 'Tablet Treo máy · 1024p · 20 FPS · 3 GB'],
        ['Siêu nhẹ', 'Tablet Nhẹ · 1024p · 2 nhân · 2 GB'],
        ['Mượt', 'Tablet Mượt · 1280p · 4 nhân · 3 GB'],
        ['Chơi game', 'Tablet Full HD · 1920p · 60 Hz · 4 GB'],
        ['Tối đa', 'Tablet Tối đa · Độ phân giải gốc · 120 Hz']
      ],
      tv: [
        ['Siêu nhẹ', 'TV Tiết kiệm · HD 720p · 2 nhân · 2 GB'],
        ['Mượt', 'TV Chuẩn HD · 1280×720 · 4 nhân · 3 GB'],
        ['Chơi game', 'TV Full HD · 1920×1080 · 60 Hz · 4 GB'],
        ['Tối đa', 'TV 4K / Tối đa · Độ phân giải gốc TV']
      ]
    };
    const PROFILE_KEY_MAP = {
      'Treo nhiều máy': 'afk',
      'Siêu nhẹ': 'lite',
      'Mượt': 'smooth',
      'Chơi game': 'gaming',
      'Tối đa': 'max'
    };
    const GRAPHICS_KEY_MAP = {
      'GPU của máy': 'opengl',
      'GPU của máy (Vulkan)': 'vulkan',
      'Tự động': 'auto',
      'Phần mềm ổn định (SwANGLE - CPU)': 'swangle',
      'Kết xuất bằng CPU': 'cpu'
    };
    function profileDisplayName(prof) {
      const k = PROFILE_KEY_MAP[prof];
      return (k && I18N && I18N.strings && I18N.strings['prof_' + k]) ? t('prof_' + k) : prof;
    }
    function graphicsOptionLabel(val) {
      const k = GRAPHICS_KEY_MAP[val];
      return (k && I18N && I18N.strings && I18N.strings['gfx_' + k]) ? t('gfx_' + k) : val;
    }
    function graphicsHintText(val) {
      const k = GRAPHICS_KEY_MAP[val];
      if (I18N && I18N.lang !== 'vi' && k && I18N.strings && I18N.strings['gfx_' + k + '_hint']) {
        return t('gfx_' + k + '_hint');
      }
      return GRAPHICS_HINTS[val] || '';
    }
    function translateStatus(title, detail) {
      if (!I18N || I18N.lang === 'vi') return [title || '', detail || ''];
      let outTitle = title || '';
      let outDetail = detail || '';
      if (outTitle === 'Đã dừng') outTitle = t('status_stopped_title');
      else if (outTitle === 'Android sẵn sàng') outTitle = t('status_ready_title');
      if (outDetail === 'Bấm Khởi động, sau đó mở CH Play.') outDetail = t('status_stopped_detail');
      else if (outDetail === 'Bấm ▶ để khởi động lại.') outDetail = t('status_stopped_restart');
      else if (outDetail === 'Mở CH Play hoặc cài APK trực tiếp.') outDetail = t('status_ready_detail');
      return [outTitle, outDetail];
    }
    function profileOptionsHtml(cat, selectedVal) {
      const kind = catGroup(cat);
      const opts = PROFILE_OPTIONS_BY_KIND[kind] || PROFILE_OPTIONS_BY_KIND.phone;
      const safeVal = opts.some(([val]) => val === selectedVal) ? selectedVal : 'Mượt';
      const recProf = (STATE && STATE.recommended_profile) || 'Mượt';
      return opts.map(([val, lbl]) => {
        const k = PROFILE_KEY_MAP[val];
        let disp = (I18N && I18N.lang !== 'vi' && k && I18N.strings && I18N.strings['prof_' + k + '_opt'])
          ? t('prof_' + k + '_opt')
          : lbl;
        if (val === recProf && kind !== 'tv') {
          disp = '★ ' + disp;
        }
        return `<option value="${val}" ${safeVal === val ? 'selected' : ''}>${esc(disp)}</option>`;
      }).join('');
    }
    function profileHintText(cat, prof) {
      const k = PROFILE_KEY_MAP[prof];
      if (I18N && I18N.lang !== 'vi' && k && I18N.strings && I18N.strings['prof_' + k + '_hint']) {
        return t('prof_' + k + '_hint');
      }
      const kind = catGroup(cat);
      if (kind === 'tv') return TV_PROFILE_HINTS[prof] || PROFILE_HINTS[prof] || '';
      if (kind === 'tablet') return TABLET_PROFILE_HINTS[prof] || PROFILE_HINTS[prof] || '';
      return PROFILE_HINTS[prof] || '';
    }
    const GRAPHICS_HINTS = {
      'GPU của máy': 'Dùng card đồ họa máy tính qua OpenGL (tự ưu tiên card rời trên laptop) — Mượt và ổn định nhất.',
      'GPU của máy (Vulkan)': 'Bật Vulkan đa luồng cho card rời NVIDIA/AMD chơi game 3D nặng (nếu gặp lỗi WebView hãy đổi lại OpenGL).',
      'Tự động': 'Để Android Emulator tự chọn chế độ đồ họa phù hợp với phần cứng máy tính.',
      'Phần mềm ổn định (SwANGLE - CPU)': 'Kết xuất phần mềm bằng CPU (ANGLE SwiftShader) — Chỉ dùng khi card đồ họa lỗi driver / đen màn hình.',
      'Kết xuất bằng CPU': 'Chạy hoàn toàn bằng CPU (SwiftShader) — Dự phòng cuối khi máy không có card đồ họa hoặc lỗi driver.'
    };
    const CAT_HINTS = {
      phone: 'Dùng chung ảnh Android 14 · 0 MB tải thêm',
      tablet: 'Dùng chung ảnh Android 14 · 0 MB tải thêm · Giao diện Tablet ngang',
      android_tv: 'Tự động tải ảnh Android TV 14 chính chủ từ Google khi tạo lần đầu',
      google_tv: 'Tự động tải ảnh Google TV 14 chính chủ từ Google khi tạo lần đầu'
    };

    let STATE = null;
    let CATALOG = null;
    let I18N = { lang: 'vi', languages: [], strings: {} };
    let WEBCAMS = [];
    let expandedIndex = null;
    let activeFilter = 'all';
    let activeTag = '';
    let selectedIds = new Set();
    let searchText = '';
    let isCreateSlide = false;
    let createCat = 'phone';
    let createApiLevel = 34;
    let createModelId = '';
    let createLocation = '';
    let createDriveLabel = '';
    let createDriveFreeGb = 0;
    let newAudioOn = true;
    let newRootOn = false;
    let proxyStatusMap = {};
    let compactStatusMap = {};
    let uninstallPanelMap = {};
    let lastMachineDigest = '';

    function getUninstallPanel(idx) {
      if (!uninstallPanelMap[idx]) {
        uninstallPanelMap[idx] = {
          open: false,
          loading: false,
          cached: false,
          apps: [],
          error: '',
          search: '',
          picked: [],
          compactAfter: true,
          feedback: '',
          feedbackError: false,
        };
      }
      return uninstallPanelMap[idx];
    }

    async function loadUninstallApps(idx) {
      const p = getUninstallPanel(idx);
      p.loading = true;
      p.error = '';
      p.feedback = '';
      p.feedbackError = false;
      renderList(true);
      try {
        const res = await window.pywebview.api.list_machine_apps(idx);
        if (res && res.ok) {
          p.apps = res.apps || [];
          p.cached = !!res.cached;
          const validSet = new Set(p.apps.map(a => a.package));
          p.picked = p.picked.filter(pkg => validSet.has(pkg));
        } else {
          p.error = (res && res.message) || 'Không đọc được danh sách app.';
        }
      } catch (err) {
        p.error = String(err);
      } finally {
        p.loading = false;
        renderList(true);
      }
    }

    async function runInlineUninstall(idx, pkgs) {
      if (!pkgs || !pkgs.length) return;
      const p = getUninstallPanel(idx);
      const doCompact = true;
      p.feedbackError = false;
      p.feedback = '';
      compactStatusMap[idx] = 'Đang xóa ứng dụng…';
      renderList(true);
      const res = await window.pywebview.api.uninstall_machine_apps(idx, pkgs, doCompact);
      if (res && res.ok) {
        compactStatusMap[idx] = res.message || '';
        if (res.pending) {
          renderList(true);
          refreshState(true);
          const pollDone = setInterval(async () => {
            const cur = (STATE && STATE.machines || []).find(item => item.index === idx);
            if (!cur || !cur.busy) {
              clearInterval(pollDone);
              p.feedback = '';
              p.picked = [];
              if (p.open) await loadUninstallApps(idx);
              renderList(true);
            }
          }, 1500);
        } else {
          const removedSet = new Set(pkgs);
          p.apps = (p.apps || []).filter(a => !removedSet.has(a.package));
          p.picked = (p.picked || []).filter(pkg => !removedSet.has(pkg));
          p.feedback = '';
          p.feedbackError = false;
          renderList(true);
          refreshState(true);
        }
      } else {
        p.feedbackError = true;
        p.feedback = (res && res.message) || 'Không xóa được ứng dụng.';
        renderList(true);
      }
    }

    function renderUninstallInlinePanel(m) {
      const p = getUninstallPanel(m.index);
      if (!p.open) return '';
      const isReady = !!(m.running && m.booted);
      const hasCachedApps = !isReady && (p.apps || []).length > 0;
      const headHtml = `
        <div class="uninstall-inline-head">
          <div class="uninstall-inline-title">
            <span>🗑 ${esc(t('uninstall_title'))}</span>
          </div>
          <div style="display:flex;align-items:center;gap:6px;">
            ${isReady ? `<button type="button" data-uninst-refresh="${m.index}" ${m.busy || p.loading ? 'disabled' : ''} class="glass-pill" style="padding:3px 9px;font-size:11px;">${esc(t('btn_rescan'))}</button>` : ''}
            <button type="button" data-uninst-close="${m.index}" class="glass-pill" style="padding:3px 9px;font-size:11px;">✕ ${esc(t('close'))}</button>
          </div>
        </div>`;

      if (!isReady && !hasCachedApps && !p.loading) {
        return `
          <div class="uninstall-inline-box">
            ${headHtml}
            <div style="font-size:12px;color:#cbd5e1;padding:4px 2px;">${esc(t('uninstall_need_boot'))}</div>
            ${p.feedback ? `<div style="font-size:11.5px;color:${p.feedbackError ? '#fca5a5' : '#6ee7b7'};">${esc(p.feedback)}</div>` : ''}
          </div>`;
      }

      const q = (p.search || '').trim().toLowerCase();
      const filteredApps = (p.apps || []).filter(a => !q || a.name.toLowerCase().includes(q) || a.package.toLowerCase().includes(q));
      const pickedSet = new Set(p.picked || []);
      let listHtml = '';
      if (p.loading) {
        listHtml = `<div style="text-align:center;color:#94a3b8;padding:16px;font-size:12px;">${esc(t('uninstall_loading'))}</div>`;
      } else if (p.error) {
        listHtml = `<div style="text-align:center;color:#fca5a5;padding:14px;font-size:12px;">${esc(p.error)}</div>`;
      } else if (!filteredApps.length) {
        listHtml = `<div style="text-align:center;color:#94a3b8;padding:14px;font-size:12px;">${esc(t('uninstall_empty'))}</div>`;
      } else {
        listHtml = filteredApps.map(a => {
          const sz = a.size_mb >= 1024 ? `${(a.size_mb / 1024).toFixed(2)} GB` : (a.size_mb > 0 ? `${a.size_mb.toFixed(1)} MB` : '—');
          const chk = pickedSet.has(a.package) ? 'checked' : '';
          return `
            <div class="uninstall-inline-row">
              <label style="display:flex;align-items:center;gap:8px;min-width:0;flex:1;cursor:pointer;">
                <input type="checkbox" class="row-chk" data-uninst-chk="${m.index}" data-pkg="${esc(a.package)}" ${chk}>
                <div style="min-width:0;">
                  <div style="font-weight:600;color:#f8fafc;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(a.name)}</div>
                  <div style="font-size:10.5px;color:#94a3b8;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(a.package)}</div>
                </div>
              </label>
              <span style="font-size:11.5px;font-weight:600;color:#fde68a;white-space:nowrap;">${esc(sz)}</span>
              <button type="button" data-uninst-one="${m.index}" data-pkg="${esc(a.package)}" ${m.busy ? 'disabled' : ''} class="glass-pill" style="padding:3px 9px;font-size:11px;color:#fca5a5;border-color:rgba(248,113,113,0.45);">${esc(t('uninstall_btn_one'))}</button>
            </div>`;
        }).join('');
      }

      const selCount = (p.picked || []).length;
      return `
        <div class="uninstall-inline-box">
          ${headHtml}
          <input type="text" class="glass-input" data-uninst-search="${m.index}" value="${esc(p.search || '')}" placeholder="${esc(t('uninstall_search'))}" style="padding:6px 10px;font-size:12px;">
          <div class="uninstall-inline-list">${listHtml}</div>
          <div class="uninstall-inline-foot" style="justify-content:flex-end;">
            <button type="button" data-uninst-selected="${m.index}" ${(!selCount || m.busy) ? 'disabled' : ''} class="glass-btn-stop pill-btn" style="padding:5px 13px;font-size:11.5px;">${esc(t('uninstall_btn_selected'))}${selCount ? ` (${selCount})` : ''}</button>
          </div>
          ${p.feedback ? `<div style="font-size:11.5px;color:${p.feedbackError ? '#fca5a5' : '#6ee7b7'};">${esc(p.feedback)}</div>` : ''}
        </div>`;
    }

    function t(key, vars) {
      let s = (I18N && I18N.strings && I18N.strings[key]) || key;
      if (vars) {
        Object.keys(vars).forEach(k => { s = s.replaceAll(`{${k}}`, String(vars[k])); });
      }
      return s;
    }

    function applyStaticI18n() {
      const setTxt = (id, key) => { const el = document.getElementById(id); if (el && I18N.strings[key]) el.textContent = t(key); };
      const setPh = (id, key) => { const el = document.getElementById(id); if (el && I18N.strings[key]) el.placeholder = t(key); };
      const setTip = (id, key) => { const el = document.getElementById(id); if (el && I18N.strings[key]) el.title = t(key); };
      const brandSub = document.querySelector('.brand-sub');
      if (brandSub && I18N.strings.app_subtitle) brandSub.textContent = t('app_subtitle');
      setTxt('btnImportBackup', 'btn_import');
      setTxt('btnArrangeWindows', 'btn_arrange');
      setTxt('btnOpenMacro', 'btn_macro');
      setTxt('btnOpenMcp', 'btn_mcp');
      setTxt('btnPickSdk', 'btn_sdk');
      setTxt('linkDonate', 'btn_donate');
      setTxt('btnOpenLog', 'btn_logs');
      setTxt('btnOpenGuide', 'btn_guide');
      setTxt('btnCheckUpdate', 'btn_update');
      setTip('btnImportBackup', 'tip_import');
      setTip('btnArrangeWindows', 'tip_arrange');
      setTip('btnPickSdk', 'tip_sdk');
      setTip('btnOpenLog', 'tip_logs');
      setTip('btnOpenGuide', 'tip_guide');
      setTip('btnCheckUpdate', 'tip_update');
      setTip('batchSelectAllWrap', 'tip_select_all');
      setTip('linkWebsite', 'tip_website');
      setTip('linkDonate', 'tip_donate');
      setTip('langSelect', 'tip_lang');
      setTxt('colDevice', 'col_device');
      setTxt('colAndroid', 'col_android');
      setTxt('colConfig', 'col_config');
      setTxt('colStorage', 'col_storage');
      setTxt('colStatus', 'col_status');
      setTxt('colActions', 'col_actions');
      setTxt('footerDiskLbl', 'footer_disk_label');
      // Slide 2 Create Studio labels
      setTxt('btnCreateBack', 'create_back');
      setTxt('createTitleText', 'create_title');
      setTxt('createSubText', 'create_sub');
      setTxt('createStep1Lbl', 'create_step1');
      setPh('modelSearch', 'create_model_search');
      setTxt('createStep2Lbl', 'create_step2');
      setTxt('createNameLbl', 'create_name_lbl');
      setPh('newMachineName', 'create_name_ph');
      setTxt('createApiLbl', 'create_android_ver');
      setTxt('createStorageLbl', 'create_storage_short');
      setTxt('newGraphicsLbl', 'lbl_graphics');
      setTxt('createAudioLbl', 'create_audio_short');
      setTxt('createProxyLbl', 'create_proxy_opt');
      setPh('newProxyAddr', 'proxy_placeholder');
      setTxt('createLocLbl', 'create_loc_lbl');
      setTxt('btnPickCreateLoc', 'create_loc_change');
      setTxt('createPickedLbl', 'create_picked_lbl');
      setTxt('btnCancelCreate', 'cancel');
      setTxt('btnConfirmCreate', 'create_submit');
      const newProxyMode = document.getElementById('newProxyMode');
      if (newProxyMode && newProxyMode.options.length > 0 && I18N.strings.proxy_none) {
        newProxyMode.options[0].textContent = t('proxy_none');
      }
      const newGfx = document.getElementById('newGraphics');
      if (newGfx) {
        Array.from(newGfx.options).forEach(opt => { opt.textContent = graphicsOptionLabel(opt.value); });
      }
      const lbl = document.getElementById('btnSlideLabel');
      if (lbl) {
        lbl.textContent = isCreateSlide
          ? t('btn_back_list')
          : (I18N.strings.btn_create ? t('btn_create').replace(/^\+\s*/, '') : 'Tạo máy mới');
      }
      setPh('machineSearch', 'search_placeholder');
      document.querySelectorAll('#filterBar button').forEach(b => {
        const map = { all: 'filter_all', phone: 'filter_phone', tablet: 'filter_tablet', tv: 'filter_tv' };
        const k = map[b.dataset.filter];
        if (k && I18N.strings[k]) b.textContent = t(k);
      });
      setTxt('btnBatchStart', 'batch_start');
      setTxt('btnBatchStop', 'batch_stop');
      setTxt('btnBatchApk', 'batch_apk');
      setTxt('btnBatchRam', 'batch_ram');
      setTxt('btnBatchProxy', 'batch_proxy');
      setTxt('btnBatchTag', 'batch_tag');
      setTxt('btnBatchClear', 'batch_clear');
      const sel = document.getElementById('langSelect');
      if (sel && I18N.languages && I18N.languages.length) {
        if (sel.options.length !== I18N.languages.length) {
          sel.innerHTML = I18N.languages.map(l => `<option value="${esc(l.code)}">${esc(l.short)} · ${esc(l.name)}</option>`).join('');
        }
        sel.value = I18N.lang || 'vi';
      }
    }

    function esc(s) {
      return String(s == null ? '' : s)
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    function linkifyVietDroid(text) {
      const safe = esc(text);
      return safe.replace(
        /(https?:\/\/)?(vietdroid\.com(?:\/[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=-]*)?)/gi,
        (match, proto, rest) => {
          const clean = rest.replace(/[).,;!?]+$/, '');
          const trail = rest.slice(clean.length);
          const href = (proto || 'https://') + clean;
          return `<a href="#" class="vd-inline-link" data-ext-url="${esc(href)}">${clean}</a>${trail}`;
        }
      );
    }

    document.addEventListener('click', (e) => {
      const a = e.target && e.target.closest ? e.target.closest('a[data-ext-url]') : null;
      if (!a) return;
      e.preventDefault();
      e.stopPropagation();
      const url = a.getAttribute('data-ext-url');
      if (url && window.pywebview && window.pywebview.api && window.pywebview.api.open_url) {
        window.pywebview.api.open_url(url);
      }
    });

    function iconSvg(cat) {
      if (cat === 'tablet') return '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="5" width="18" height="14" rx="2.5"/><circle cx="18.5" cy="12" r="0.8" fill="currentColor"/></svg>';
      if (cat === 'android_tv' || cat === 'google_tv' || cat === 'tv') return '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="2.5" y="4.5" width="19" height="13" rx="2"/><path d="M8 20.5h8M12 17.5v3"/></svg>';
      return '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="6.5" y="2.5" width="11" height="19" rx="2.5"/><path d="M11 18.5h2"/></svg>';
    }

    function catGroup(cat) {
      return (cat === 'android_tv' || cat === 'google_tv') ? 'tv' : cat;
    }

    const QUICK_BAR_ITEMS = [
      { act: 'back', label: '◁', tipKey: 'tip_q_back' },
      { act: 'home', label: '○', tipKey: 'tip_q_home' },
      { act: 'recents', label: '▢', tipKey: 'tip_q_recents', hideTv: true },
      { act: 'volume_down', label: '🔉 −', tipKey: 'tip_q_vol_down' },
      { act: 'volume_up', label: '🔊 +', tipKey: 'tip_q_vol_up' },
      { act: 'rotate', label: '↺ Xoay', tipKey: 'tip_q_rotate', hideTv: true },
      { act: 'shake', label: '📳 Lắc', tipKey: 'tip_q_shake', hideTv: true },
      { act: 'ontop', label: '📌 Ghim', tipKey: 'tip_q_ontop', onlyWin: true },
      { act: 'fullscreen', label: '⛶ Toàn màn', tipKey: 'tip_q_fullscreen', onlyWin: true },
      { act: 'screenshot', label: '📷 Chụp', tipKey: 'tip_q_shot' },
      { act: 'power', label: '⏻', tipKey: 'tip_q_power' }
    ];

    function renderQuickBar(m) {
      const ready = m.running && m.booted && !m.busy;
      const canWinCtrl = m.running && !m.busy;
      const offTip = m.running ? t('tip_q_wait_boot') : t('tip_q_start_first');
      const btns = QUICK_BAR_ITEMS
        .filter(item => !(item.hideTv && m.is_tv) && !(item.onlyWin && !(STATE && STATE.ontop_supported)))
        .map(item => {
          const isShaking = item.act === 'shake' && m.running && m.shaking;
          const isPinned = item.act === 'ontop' && m.running && m.always_on_top;
          const isFull = item.act === 'fullscreen' && m.running && m.fullscreen;
          const enabled = (item.act === 'ontop' || item.act === 'fullscreen') ? canWinCtrl : ready;
          const lbl = item.act === 'rotate' ? ('↺ ' + t('btn_rotate'))
            : (item.act === 'shake' ? ('📳 ' + (isShaking ? t('btn_shaking') : t('btn_shake')))
            : (item.act === 'ontop' ? ('📌 ' + (isPinned ? t('btn_ontop_active') : t('btn_ontop')))
            : (item.act === 'fullscreen' ? ('⛶ ' + (isFull ? t('btn_fullscreen_exit') : t('btn_fullscreen')))
            : (item.act === 'screenshot' ? ('📷 ' + t('btn_screenshot')) : item.label))));
          const tip = isShaking
            ? t('tip_q_shaking_on')
            : (isPinned ? t('tip_q_pinned_on')
            : (isFull ? t('tip_q_full_on') : (enabled ? t(item.tipKey) : offTip)));
          const pinStyle = isPinned ? 'style="color:#fde68a;border-color:rgba(251,191,36,0.65);background:linear-gradient(135deg,rgba(245,158,11,0.34),rgba(217,119,6,0.38));"' : '';
          return `<button data-quick="${item.act}" data-mid="${m.index}" ${enabled ? '' : 'disabled'} ${pinStyle} class="glass-pill quick-btn ${(isShaking || isPinned || isFull) ? 'is-active' : ''}" title="${esc(tip)}">${lbl}</button>`;
        })
        .join('');
      const syncState = (STATE && STATE.multi_sync) || {};
      const syncOnForThis = !!(syncState.active && (syncState.master_id === m.index || (syncState.slave_ids || []).includes(m.index)));
      const macroState = (STATE && STATE.macro) || {};
      const macroOn = !!(macroState.recording || macroState.playing);
      const mcpOn = !!m.mcp_enabled;
      return `
        <div class="drawer-left-card">
          <div class="col-heading">${esc(t('quick_controls'))}</div>
          <div class="quick-bar-grid">
            ${btns}
            <button data-open-shots="1" class="glass-pill quick-btn" title="${esc(t('tip_shots_dir'))}">📁 ${esc(t('btn_shots_dir'))}</button>
            <button data-act="push_file" data-mid="${m.index}" ${ready ? '' : 'disabled'} class="glass-pill quick-btn" title="${esc(t('drop_hint'))}">📂 ${esc(t('btn_push_file'))}</button>
            <button data-act="open_sync" data-mid="${m.index}" ${ready ? '' : 'disabled'} class="glass-pill quick-btn ${syncOnForThis ? 'is-active' : ''}" style="color:#fde68a;border-color:rgba(251,191,36,0.38);" title="${esc(t('tip_sync'))}">${esc(syncOnForThis ? t('btn_sync_active') : t('btn_sync'))}</button>
            <button data-act="open_macro" data-mid="${m.index}" ${ready ? '' : 'disabled'} class="glass-pill quick-btn ${macroOn ? 'is-active' : ''}" style="color:#e9d5ff;border-color:rgba(192,132,252,0.38);" title="${esc(t('tip_macro'))}">${esc(t('btn_macro'))}</button>
            <button data-act="open_mcp" data-mid="${m.index}" class="glass-pill quick-btn ${mcpOn ? 'is-active' : ''}" style="color:#6ee7b7;border-color:rgba(52,211,153,0.38);" title="${esc(t('tip_mcp'))}">${esc(t('btn_mcp'))}</button>
          </div>
          <div class="drop-zone" data-dropzone="${m.index}" title="${esc(t('drop_hint'))}">${esc(t('drop_hint'))}</div>
        </div>
      `;
    }

    function isAlertText(text) {
      const s = String(text || '').toLowerCase();
      return /⚠|lỗi|cảnh báo|không đủ|không thể|không tìm|không tạo|không kiểm tra|thất bại|thoát do lỗi|chưa khởi động|chưa cài|chưa lưu|chưa xóa|chưa dừng|chưa tạo|chưa mở|chưa có|chậm phản hồi|hỏng|ngắt kết nối|thiếu|hãy chọn|nhập host/.test(s);
    }

    function showModal({ title, desc, bodyHtml, wide, onMount, inputVal, placeholder, buttons }) {
      const bd = document.getElementById('modalBackdrop');
      const box = document.getElementById('modalBox');
      if (box) box.classList.toggle('is-wide', !!wide);
      const tEl = document.getElementById('modalTitle');
      tEl.textContent = title || 'VietDroid';
      tEl.style.color = isAlertText(title) ? '#f87171' : '#ffffff';
      const dEl = document.getElementById('modalDesc');
      dEl.innerHTML = linkifyVietDroid(desc || '');
      dEl.style.display = desc ? 'block' : 'none';
      const slot = document.getElementById('modalBodySlot');
      if (slot) {
        if (bodyHtml) {
          slot.innerHTML = bodyHtml;
          slot.classList.add('is-visible');
          if (onMount) onMount(slot);
        } else {
          slot.innerHTML = '';
          slot.classList.remove('is-visible');
        }
      }
      const inp = document.getElementById('modalInput');
      if (inputVal !== undefined) {
        inp.style.display = 'block';
        inp.value = inputVal;
        inp.placeholder = placeholder || '';
        setTimeout(() => { inp.focus(); inp.select(); }, 30);
      } else {
        inp.style.display = 'none';
      }
      const act = document.getElementById('modalActions');
      act.innerHTML = '';
      (buttons || []).forEach(b => {
        const btn = document.createElement('button');
        btn.className = b.cls || 'glass-pill';
        btn.textContent = b.label;
        btn.onclick = () => {
          const val = inp.value;
          if (!b.keepOpen) bd.classList.remove('is-open');
          if (b.onClick) b.onClick(val, slot);
        };
        act.appendChild(btn);
      });
      bd.classList.add('is-open');
    }

    function setSlide(toCreate) {
      isCreateSlide = toCreate;
      document.getElementById('slideTrack').classList.toggle('show-create', toCreate);
      document.getElementById('btnSlideIcon').textContent = toCreate ? '←' : '+';
      document.getElementById('btnSlideLabel').textContent = toCreate
        ? t('btn_back_list')
        : (I18N && I18N.strings && I18N.strings.btn_create ? t('btn_create').replace(/^\+\s*/, '') : 'Tạo máy mới');
      if (toCreate && STATE) {
        createApiLevel = 34;
        document.getElementById('newMachineName').value = `Máy ${STATE.next_index}`;
        createLocation = STATE.default_create_dir || '';
        createDriveLabel = STATE.create_drive_label || '';
        createDriveFreeGb = STATE.create_drive_free_gb || 0;
        document.getElementById('createLocText').textContent = createLocation;
        document.getElementById('newProfile').value = STATE.recommended_profile || 'Mượt';
        if (STATE.default_graphics) {
          document.getElementById('newGraphics').value = STATE.default_graphics;
        }
        renderCreateCategories();
        renderCreateModels();
      }
    }

    function renderBanner() {
      const strip = document.getElementById('bannerStrip');
      const setup = STATE && STATE.sdk_setup;
      const notice = STATE && STATE.notice;
      const rail = document.getElementById('bannerProgressRail');
      const fill = document.getElementById('bannerProgressFill');
      const actBtn = document.getElementById('btnBannerAction');
      const closeBtn = document.getElementById('btnBannerClose');

      if (setup && setup.active) {
        strip.classList.add('is-visible');
        strip.classList.remove('is-error');
        document.getElementById('bannerTitle').textContent = setup.title || 'Đang tải thành phần Android 14…';
        document.getElementById('bannerDetail').textContent = setup.detail || '';
        document.getElementById('bannerPercent').textContent = `${Math.round(setup.percent || 0)}%`;
        rail.style.display = 'block';
        fill.style.width = `${Math.max(2, Math.min(100, setup.percent || 0))}%`;
        actBtn.style.display = 'inline-flex';
        actBtn.textContent = 'Hủy tải';
        actBtn.onclick = () => window.pywebview.api.cancel_sdk_setup();
        closeBtn.style.display = 'none';
      } else if (notice && notice.text) {
        strip.classList.add('is-visible');
        strip.classList.toggle('is-error', isAlertText((notice.title || '') + ' ' + (notice.text || '')));
        document.getElementById('bannerTitle').textContent = notice.title || 'Thông báo';
        document.getElementById('bannerDetail').innerHTML = linkifyVietDroid(notice.text);
        document.getElementById('bannerPercent').textContent = '';
        rail.style.display = 'none';
        if (notice.action_label && notice.action_id) {
          actBtn.style.display = 'inline-flex';
          actBtn.textContent = notice.action_label;
          actBtn.onclick = () => window.pywebview.api.run_banner_action(notice.action_id);
        } else {
          actBtn.style.display = 'none';
        }
        closeBtn.style.display = 'inline-flex';
      } else {
        strip.classList.remove('is-visible', 'is-error');
      }
    }

    function renderList(force) {
      if (!STATE) return;
      const machines = STATE.machines || [];
      const runningCount = machines.filter(m => m.running).length;
      document.getElementById('deviceCountLabel').innerHTML =
        esc(t('machines_count', { total: machines.length, running: runningCount }));
      document.getElementById('totalDisk').textContent = STATE.total_disk_label || '0 GB';
      document.getElementById('sdkPathLabel').textContent = STATE.sdk_path || '';
      document.getElementById('versionLabel').textContent = `v${STATE.version || ''}`;
      document.getElementById('footerStatus').textContent = STATE.sdk_installed ? ('● ' + t('status_ready')) : ('● ' + t('sdk_not_installed'));
      document.getElementById('footerStatus').style.color = STATE.sdk_installed ? '#6ee7b7' : '#f87171';

      // Prune stale selectedIds & update Batch Bar + Select All checkbox
      const validIds = new Set(machines.map(m => m.index));
      selectedIds.forEach(id => { if (!validIds.has(id)) selectedIds.delete(id); });
      const qPre = searchText.trim().toLowerCase();
      const visibleMachines = machines.filter(m => {
        const okCat = activeFilter === 'all' || catGroup(m.category) === activeFilter;
        const okTag = !activeTag || (m.tags || []).includes(activeTag);
        const okQ = !qPre || m.name.toLowerCase().includes(qPre) || m.model_label.toLowerCase().includes(qPre) || (m.tags || []).some(tg => tg.toLowerCase().includes(qPre));
        return okCat && okTag && okQ;
      });
      const batchBar = document.getElementById('batchBar');
      if (batchBar) {
        batchBar.classList.toggle('is-visible', selectedIds.size > 0);
        document.getElementById('batchCountLabel').textContent = t('batch_selected', { n: selectedIds.size });
        const selAllChk = document.getElementById('batchSelectAll');
        const selAllLbl = document.getElementById('batchSelectAllLabel');
        if (selAllChk) {
          const allVisSelected = visibleMachines.length > 0 && visibleMachines.every(m => selectedIds.has(m.index));
          selAllChk.checked = allVisSelected;
          selAllChk.indeterminate = !allVisSelected && selectedIds.size > 0;
          if (selAllLbl) selAllLbl.textContent = allVisSelected ? t('batch_selected_all') : t('batch_select_all');
        }
      }

      // Dynamic Tag Filter pills
      const allTags = Array.from(new Set(machines.flatMap(m => m.tags || []))).sort();
      if (activeTag && !allTags.includes(activeTag)) activeTag = '';
      const tagBar = document.getElementById('tagFilterBar');
      if (tagBar) {
        tagBar.innerHTML = allTags.map(tg =>
          `<button data-tag-filter="${esc(tg)}" class="glass-pill ${activeTag === tg ? 'is-active' : ''}" style="font-size:11px;padding:4px 9px;">#${esc(tg)}</button>`
        ).join('');
        tagBar.querySelectorAll('[data-tag-filter]').forEach(b => {
          b.onclick = () => {
            const tg = b.dataset.tagFilter;
            activeTag = (activeTag === tg) ? '' : tg;
            renderList(true);
          };
        });
      }

      // Avoid clobbering focused inputs during background polling
      const activeEl = document.activeElement;
      const typingInsideList = activeEl && activeEl.closest && activeEl.closest('#machineList') && (activeEl.tagName === 'INPUT' || activeEl.tagName === 'SELECT');
      const digest = JSON.stringify({
        machines, expandedIndex, activeFilter, activeTag, selected: Array.from(selectedIds), searchText, proxyStatusMap, compactStatusMap, uninstallPanelMap, lang: I18N.lang, webcams: WEBCAMS
      });
      if (!force && (typingInsideList || digest === lastMachineDigest)) return;
      lastMachineDigest = digest;

      const q = searchText.trim().toLowerCase();
      const filtered = machines.filter(m => {
        const okCat = activeFilter === 'all' || catGroup(m.category) === activeFilter;
        const okTag = !activeTag || (m.tags || []).includes(activeTag);
        const okQ = !q || m.name.toLowerCase().includes(q) || m.model_label.toLowerCase().includes(q) || (m.tags || []).some(tg => tg.toLowerCase().includes(q));
        return okCat && okTag && okQ;
      });

      const container = document.getElementById('machineList');
      if (!filtered.length) {
        container.innerHTML = `<div style="padding:36px;text-align:center;color:#94a3b8;">${esc(t('empty_list'))}</div>`;
        return;
      }

      container.innerHTML = filtered.map(m => {
        const isOpen = m.index === expandedIndex;
        const locked = m.running || m.busy;
        const pMsg = proxyStatusMap[m.index] || (m.proxy_mode === 'none' ? t('proxy_off') : m.proxy_mode.toUpperCase());
        const cMsg = m.action_msg || m.compact_msg || compactStatusMap[m.index] || '';
        const km = m.keymap || {};
        const [dispStatusTitle, dispStatusDetail] = translateStatus(m.status_title, m.status_detail);
        const statusHtml = m.busy
          ? `<span class="status-busy">● ${esc(t('status_busy'))}</span>`
          : (m.running ? `<span class="status-on">● ${esc(t('status_running'))}</span>` : `<span class="status-off">${esc(t('status_stopped'))}</span>`);

        return `
          <div class="glass-card ${m.running ? 'is-running' : ''} ${isOpen ? 'is-expanded' : ''}">
            ${m.running ? '<div class="running-bar"></div>' : ''}
            <div class="machine-row" data-toggle-row="${m.index}">
              <div class="cell-device">
                <input type="checkbox" class="row-chk" data-select-mid="${m.index}" ${selectedIds.has(m.index) ? 'checked' : ''} title="${esc(t('tip_select_row'))}">
                <div class="dev-icon ${m.running ? 'is-running' : ''}">${iconSvg(m.category)}</div>
                <div style="min-width:0;">
                  <div class="dev-name">${esc(m.name)}</div>
                  <div class="dev-model">${esc(m.model_label)}</div>
                </div>
              </div>
              <div class="cell-android">
                <div>${esc(m.api_label || 'Android 14 · API 34')}</div>
                <div class="sub">${esc(m.resolution)}</div>
              </div>
              <div class="cell-badges">
                <span class="chip">${esc(profileDisplayName(m.profile))}</span>
                ${m.running && m.ram_label ? `<span class="chip chip-ram">${esc(m.ram_label)}</span>` : ''}
                ${m.eco_mode ? '<span class="chip chip-eco">🌙 Eco</span>' : ''}
                ${m.running && m.always_on_top ? '<span class="chip chip-ontop">📌 On-Top</span>' : ''}
                ${m.running && m.fullscreen ? '<span class="chip chip-ram">⛶ Full</span>' : ''}
                ${km.active ? `<span class="chip chip-km">⌨ ${esc(t('btn_keymap'))}</span>` : ''}
                ${m.root_mode ? '<span class="chip chip-root">Root</span>' : ''}
                ${m.proxy_mode !== 'none' ? `<span class="chip chip-proxy">${esc(m.proxy_mode.toUpperCase())}</span>` : ''}
                ${(m.tags || []).map(tg => `<span class="tag-pill">#${esc(tg)}</span>`).join('')}
              </div>
              <div class="cell-disk">
                <div class="used">${esc(m.disk_used_label)}</div>
                <div class="cap">/ ${m.actual_storage_gb || m.storage_gb} GB</div>
              </div>
              <div class="cell-status">${statusHtml}</div>
              <div class="cell-actions">
                <button data-play="${m.index}" ${m.busy ? 'disabled' : ''} title="${esc(m.running ? t('tip_stop_vm') : t('tip_start_vm'))}" class="${m.running ? 'glass-btn-stop icon-btn' : 'glass-btn-start'}">
                  ${m.running
                    ? '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>'
                    : '<svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.14v14l11-7-11-7Z"/></svg>'}
                </button>
                <button data-expand="${m.index}" title="${esc(isOpen ? t('tip_collapse') : t('tip_expand'))}" class="glass-pill btn-dots ${isOpen ? 'is-active' : ''}">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><circle cx="6" cy="12" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="18" cy="12" r="1.8"/></svg>
                </button>
              </div>
            </div>

            ${isOpen ? `
              <div class="glass-drawer">
                <div class="drawer-split">
                  <!-- LEFT 1/3: Quick Controls + Machine Actions -->
                  <div class="drawer-left-col">
                    ${renderQuickBar(m)}
                    <div class="drawer-left-card">
                      <div class="col-heading">${esc(t('machine_actions'))}</div>
                      <div class="drawer-actions-left">
                        ${!(m.root_mode && !m.is_tv) ? `<button data-act="playstore" data-mid="${m.index}" ${(!m.running || !m.booted || m.busy) ? 'disabled' : ''} class="glass-pill">▶ ${esc(t('btn_play_store'))}</button>` : ''}
                        <button data-act="apk" data-mid="${m.index}" ${(!m.running || !m.booted || m.busy) ? 'disabled' : ''} class="glass-pill">↓ ${esc(t('btn_install_apk'))}</button>
                        ${(STATE.keymap_supported && !m.is_tv) ? `<button data-act="keymap" data-mid="${m.index}" ${(!m.running || m.busy) ? 'disabled' : ''} class="glass-pill ${(km.editing || km.active) ? 'is-active' : ''}" style="color:#e9d5ff;border-color:rgba(192,132,252,0.45);">⌨ ${esc(t('btn_keymap'))}</button>` : ''}
                        <button data-act="clean_ram" data-mid="${m.index}" ${(!m.running || !m.booted || m.busy) ? 'disabled' : ''} class="glass-pill" style="color:#bae6fd;border-color:rgba(56,189,248,0.42);">🧹 ${esc(t('btn_trim_ram'))}</button>
                        ${!m.is_tv ? `<button data-act="eco" data-mid="${m.index}" ${(!m.running || !m.booted || m.busy) ? 'disabled' : ''} class="glass-pill ${m.eco_mode ? 'is-active' : ''}" style="color:#a7f3d0;border-color:rgba(52,211,153,0.42);">🌙 ${esc(m.eco_mode ? t('eco_active_label') : t('btn_eco'))}</button>` : ''}
                        <button data-act="uninstall_apps" data-mid="${m.index}" ${m.busy ? 'disabled' : ''} class="glass-pill ${getUninstallPanel(m.index).open ? 'is-active' : ''}" style="color:#fda4af;border-color:rgba(251,113,133,0.42);">🗑 ${esc(t('btn_uninstall_apps'))}</button>
                        <button data-act="backup" data-mid="${m.index}" ${(m.running || m.busy) ? 'disabled' : ''} class="glass-pill" style="color:#fde68a;border-color:rgba(252,211,77,0.42);">📦 ${esc(t('btn_backup'))}</button>
                        <button data-act="coldboot" data-mid="${m.index}" ${m.busy ? 'disabled' : ''} class="glass-pill">↻ ${esc(t('btn_restart'))}</button>
                        <button data-act="rename" data-mid="${m.index}" ${m.busy ? 'disabled' : ''} class="glass-pill">✎ ${esc(t('btn_rename'))}</button>
                        <button data-act="shortcut" data-mid="${m.index}" ${m.busy ? 'disabled' : ''} class="glass-pill">${esc(t('btn_desktop'))}</button>
                      </div>
                      <div class="drawer-delete-row">
                        <button data-act="delete" data-mid="${m.index}" ${(m.running || m.busy) ? 'disabled' : ''} class="glass-btn-stop pill-btn">✕ ${esc(t('btn_delete'))}</button>
                      </div>
                    </div>
                  </div>

                  <!-- RIGHT 2/3: Status Notice Box + Settings -->
                  <div class="drawer-right-col">
                    <div class="drawer-notice-box ${isAlertText(m.status_title + ' ' + m.status_detail) ? 'is-error' : ''}">
                      <div class="drawer-notice-main">
                        <span class="drawer-notice-dot ${m.running && m.booted ? 'is-running' : ''}"></span>
                        <span><strong>${esc(dispStatusTitle)}</strong> — ${linkifyVietDroid(dispStatusDetail)}</span>
                      </div>
                      ${cMsg ? `<span class="drawer-notice-pill ${isAlertText(cMsg) ? 'is-error' : ''}">${linkifyVietDroid(cMsg)}</span>` : ''}
                    </div>
                    ${renderUninstallInlinePanel(m)}

                    <div class="settings-grid">
                  <div class="settings-col">
                    <div class="col-heading">${esc(t('perf_graphics'))}</div>

                    <div class="field-block">
                      <label class="field-label">${esc(t('lbl_perf_mode'))}</label>
                      <select data-field="profile" data-mid="${m.index}" ${locked ? 'disabled' : ''} class="glass-input">
                        ${profileOptionsHtml(m.category, m.profile)}
                      </select>
                      <p class="field-hint">${esc(profileHintText(m.category, m.profile))}</p>
                    </div>

                    <div class="field-block">
                      <label class="field-label">${esc(t('lbl_graphics'))}</label>
                      <select data-field="graphics" data-mid="${m.index}" ${locked ? 'disabled' : ''} class="glass-input">
                        <option value="GPU của máy" ${m.graphics === 'GPU của máy' ? 'selected' : ''}>${esc(graphicsOptionLabel('GPU của máy'))}</option>
                        <option value="GPU của máy (Vulkan)" ${m.graphics === 'GPU của máy (Vulkan)' ? 'selected' : ''}>${esc(graphicsOptionLabel('GPU của máy (Vulkan)'))}</option>
                        <option value="Tự động" ${m.graphics === 'Tự động' ? 'selected' : ''}>${esc(graphicsOptionLabel('Tự động'))}</option>
                        <option value="Phần mềm ổn định (SwANGLE - CPU)" ${m.graphics === 'Phần mềm ổn định (SwANGLE - CPU)' ? 'selected' : ''}>${esc(graphicsOptionLabel('Phần mềm ổn định (SwANGLE - CPU)'))}</option>
                        <option value="Kết xuất bằng CPU" ${m.graphics === 'Kết xuất bằng CPU' ? 'selected' : ''}>${esc(graphicsOptionLabel('Kết xuất bằng CPU'))}</option>
                      </select>
                      <p class="field-hint">${esc(graphicsHintText(m.graphics))}</p>
                    </div>

                    <div class="field-block">
                      <label class="field-label">${esc(t('lbl_storage'))}</label>
                      <select data-field="storage_gb" data-mid="${m.index}" ${(locked || m.has_userdata) ? 'disabled' : ''} class="glass-input">
                        ${(m.has_userdata && m.actual_storage_gb && ![8, 16, 32, 64].includes(m.actual_storage_gb)) ? `<option value="${m.actual_storage_gb}" selected>${m.actual_storage_gb} GB</option>` : ''}
                        <option value="8" ${(m.actual_storage_gb || m.storage_gb) == 8 ? 'selected' : ''}>${esc(t('sto_8'))}</option>
                        <option value="16" ${(m.actual_storage_gb || m.storage_gb) == 16 ? 'selected' : ''}>${esc(t('sto_16'))}</option>
                        <option value="32" ${(m.actual_storage_gb || m.storage_gb) == 32 ? 'selected' : ''}>${esc(t('sto_32'))}</option>
                        <option value="64" ${(m.actual_storage_gb || m.storage_gb) == 64 ? 'selected' : ''}>${esc(t('sto_64'))}</option>
                      </select>
                      ${(m.has_userdata && m.actual_storage_gb > 0 && m.actual_storage_gb <= 6)
                        ? `<p class="field-hint" style="color:#fde68a;">⚠ Máy cũ này tạo ở phân vùng gốc <strong>${m.actual_storage_gb} GB</strong> (Android 14/16 mã hóa không tự nới phân vùng sau khi đã tạo). Hãy tạo máy mới chọn 16–32 GB để cài TikTok/game nặng thoải mái.</p>`
                        : ((!m.has_userdata && m.drive_free_gb > 0 && m.drive_free_gb < (m.storage_gb * 1.22))
                            ? `<p class="field-hint is-error">⚠ ${esc(t('sto_free_prefix', { drive: m.drive_label }))} ${m.drive_free_gb.toFixed(1)} GB (&lt; ${m.storage_gb} GB).</p>`
                            : `<p class="field-hint">${m.drive_free_gb > 0 ? `${esc(t('sto_free_prefix', { drive: m.drive_label }))} <strong>${m.drive_free_gb.toFixed(1)} GB</strong> · ` : ''}${esc(t('sto_hint_tail'))}</p>`)}
                    </div>
                  </div>

                  <div class="settings-col right-col">
                    <div class="col-heading">${esc(t('utils_proxy'))}</div>

                    <div class="toggle-row">
                      <div>
                        <div class="toggle-title">${esc(t('lbl_audio'))}</div>
                        <div class="toggle-sub">${esc(t('lbl_audio_desc'))}</div>
                      </div>
                      <button data-toggle="audio" data-mid="${m.index}" ${locked ? 'disabled' : ''} type="button" class="toggle-track ${m.audio ? 'is-on' : ''}"><span class="toggle-thumb"></span></button>
                    </div>

                    ${m.is_tv ? `
                    <div class="toggle-row" style="border-radius:12px;padding:8px 10px;background:rgba(56,189,248,0.08);border:1px solid rgba(125,211,252,0.22);">
                      <div>
                        <div class="toggle-title" style="color:#bae6fd;">🎮 Android TV / Google TV</div>
                        <div class="toggle-sub">↑ ↓ ← → · Enter · Esc</div>
                      </div>
                    </div>
                    ` : `
                    <div class="toggle-row">
                      <div>
                        <div class="toggle-title">${esc(t('lbl_root'))}</div>
                        <div class="toggle-sub">${esc(m.api_level === 36 ? t('root_android14_only') : t('lbl_root_desc'))}</div>
                      </div>
                      <button data-toggle="root_mode" data-mid="${m.index}" ${(locked || m.api_level === 36) ? 'disabled' : ''} type="button" class="toggle-track ${m.root_mode ? 'is-on' : ''}"><span class="toggle-thumb"></span></button>
                    </div>

                    <div class="toggle-row">
                      <div>
                        <div class="toggle-title">${esc(t('lbl_auto_ram'))}</div>
                        <div class="toggle-sub">${esc(t('lbl_auto_ram_desc'))}</div>
                      </div>
                      <button data-toggle="auto_clean_ram" data-mid="${m.index}" ${(m.busy || m.eco_mode) ? 'disabled' : ''} type="button" class="toggle-track ${(m.auto_clean_ram || m.eco_mode) ? 'is-on' : ''}"><span class="toggle-thumb"></span></button>
                    </div>
                    `}

                    <div class="field-block">
                      <label class="field-label">${esc(t('lbl_tags'))}</label>
                      <input data-field="tags_csv" data-mid="${m.index}" ${m.busy ? 'disabled' : ''} type="text" value="${esc((m.tags || []).join(', '))}" placeholder="${esc(t('lbl_tags_placeholder'))}" class="glass-input">
                    </div>

                    <div class="field-block" style="padding-top:8px;border-top:1px solid rgba(255,255,255,0.10);">
                      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
                        <label class="field-label">${esc(t('lbl_proxy'))}</label>
                        <span style="font-size:11px;color:${isAlertText(pMsg) ? '#f87171' : '#6ee7b7'};font-weight:600;">${esc(pMsg)}</span>
                      </div>
                      <div class="proxy-row">
                        <select data-field="proxy_mode" data-mid="${m.index}" ${locked ? 'disabled' : ''} class="glass-input">
                          <option value="none" ${m.proxy_mode === 'none' ? 'selected' : ''}>${esc(t('proxy_none'))}</option>
                          <option value="http" ${m.proxy_mode === 'http' ? 'selected' : ''}>HTTP</option>
                          <option value="socks5" ${m.proxy_mode === 'socks5' ? 'selected' : ''}>SOCKS5</option>
                        </select>
                        <input data-field="proxy_address" data-mid="${m.index}" ${locked ? 'disabled' : ''} type="text" value="${esc(m.proxy_address)}" placeholder="${esc(t('proxy_placeholder'))}" class="glass-input">
                        <button data-act="test_proxy" data-mid="${m.index}" class="glass-pill" style="color:#a5f3fc;padding:6px 11px;">${esc(t('lbl_proxy_test'))}</button>
                      </div>
                      <p class="field-hint">${esc(locked ? t('proxy_hint_locked') : t('proxy_hint'))}</p>
                    </div>
                  </div>
                </div>
                  </div>
                </div>
              </div>
            ` : ''}
          </div>
        `;
      }).join('');

      bindListEvents(container);
    }

    function bindListEvents(container) {
      container.querySelectorAll('[data-toggle-row]').forEach(row => {
        row.addEventListener('click', (e) => {
          if (e.target.closest('[data-play]') || e.target.closest('[data-select-mid]')) return;
          const idx = Number(row.dataset.toggleRow);
          expandedIndex = (expandedIndex === idx) ? null : idx;
          renderList(true);
        });
      });

      container.querySelectorAll('[data-select-mid]').forEach(chk => {
        chk.addEventListener('change', (e) => {
          e.stopPropagation();
          const idx = Number(chk.dataset.selectMid);
          if (chk.checked) selectedIds.add(idx);
          else selectedIds.delete(idx);
          renderList(true);
        });
      });

      container.querySelectorAll('[data-dropzone]').forEach(dz => {
        const idx = Number(dz.dataset.dropzone);
        dz.addEventListener('click', async () => {
          const res = await window.pywebview.api.push_files(idx, null);
          if (res && res.message) compactStatusMap[idx] = res.message;
          refreshState(true);
        });
        dz.addEventListener('dragover', (e) => { e.preventDefault(); dz.classList.add('is-dragover'); });
        dz.addEventListener('dragleave', () => dz.classList.remove('is-dragover'));
        dz.addEventListener('drop', async (e) => {
          e.preventDefault();
          dz.classList.remove('is-dragover');
          const paths = [];
          if (e.dataTransfer && e.dataTransfer.files) {
            for (const f of e.dataTransfer.files) {
              if (f.path) paths.push(f.path);
            }
          }
          const res = await window.pywebview.api.push_files(idx, paths.length ? paths : null);
          if (res && res.message) compactStatusMap[idx] = res.message;
          refreshState(true);
        });
      });

      container.querySelectorAll('[data-play]').forEach(btn => {
        btn.addEventListener('click', async (e) => {
          e.stopPropagation();
          const idx = Number(btn.dataset.play);
          const m = (STATE.machines || []).find(x => x.index === idx);
          if (!m) return;
          if (m.running) await window.pywebview.api.stop_machine(idx);
          else await window.pywebview.api.start_machine(idx, false);
          refreshState(true);
        });
      });

      container.querySelectorAll('[data-field]').forEach(el => {
        el.addEventListener('change', async () => {
          const idx = Number(el.dataset.mid);
          const field = el.dataset.field;
          const val = field === 'storage_gb' ? Number(el.value) : el.value;
          await window.pywebview.api.update_machine(idx, { [field]: val });
          refreshState(true);
        });
      });

      container.querySelectorAll('[data-toggle]').forEach(btn => {
        btn.addEventListener('click', async () => {
          const idx = Number(btn.dataset.mid);
          const field = btn.dataset.toggle;
          const m = (STATE.machines || []).find(x => x.index === idx);
          if (!m) return;
          await window.pywebview.api.update_machine(idx, { [field]: !m[field] });
          refreshState(true);
        });
      });

      container.querySelectorAll('[data-quick]').forEach(btn => {
        btn.addEventListener('click', async () => {
          const idx = Number(btn.dataset.mid);
          const act = btn.dataset.quick;
          if (act === 'screenshot') {
            compactStatusMap[idx] = 'Đang chụp màn hình…';
            renderList(true);
          }
          const res = await window.pywebview.api.quick_control(idx, act);
          if (res && res.message) compactStatusMap[idx] = res.message;
          refreshState(true);
        });
      });

      container.querySelectorAll('[data-open-shots]').forEach(btn => {
        btn.addEventListener('click', () => window.pywebview.api.open_screenshots());
      });

      container.querySelectorAll('[data-act]').forEach(btn => {
        btn.addEventListener('click', async () => {
          const act = btn.dataset.act;
          const idx = Number(btn.dataset.mid);
          const m = (STATE.machines || []).find(x => x.index === idx);
          if (!m) return;
          if (act === 'playstore') {
            await window.pywebview.api.open_store(idx);
          } else if (act === 'push_file') {
            const res = await window.pywebview.api.push_files(idx, null);
            if (res && res.message) compactStatusMap[idx] = res.message;
            refreshState(true);
          } else if (act === 'apk') {
            await window.pywebview.api.install_apk(idx);
          } else if (act === 'keymap') {
            const res = await window.pywebview.api.open_keymap_editor(idx);
            if (res && res.message) compactStatusMap[idx] = res.message;
          } else if (act === 'clean_ram') {
            compactStatusMap[idx] = 'Đang dọn RAM & xả cache nền…';
            renderList(true);
            await window.pywebview.api.clean_ram(idx);
          } else if (act === 'eco') {
            compactStatusMap[idx] = m.eco_mode ? 'Đang tắt chế độ Treo game…' : 'Đang bật chế độ Treo game (Eco)…';
            renderList(true);
            await window.pywebview.api.toggle_eco(idx);
          } else if (act === 'coldboot') {
            await window.pywebview.api.start_machine(idx, true);
          } else if (act === 'shortcut') {
            await window.pywebview.api.create_shortcut(idx);
          } else if (act === 'uninstall_apps') {
            const p = getUninstallPanel(idx);
            p.open = !p.open;
            if (p.open) {
              loadUninstallApps(idx);
            } else {
              renderList(true);
            }
            return;
          } else if (act === 'open_sync') {
            openSyncModal(idx);
            return;
          } else if (act === 'open_macro') {
            openMacroModal(idx);
            return;
          } else if (act === 'open_mcp') {
            openMcpModal(idx);
            return;
          } else if (act === 'compact') {
            compactStatusMap[idx] = 'Đang thu gọn đĩa ảo (giữ nguyên dữ liệu)…';
            renderList(true);
            const res = await window.pywebview.api.compact_machine(idx);
            compactStatusMap[idx] = (res && res.message) ? res.message : '';
            refreshState(true);
          } else if (act === 'backup') {
            await window.pywebview.api.export_machine(idx);
            refreshState(true);
          } else if (act === 'test_proxy') {
            const addrEl = container.querySelector(`input[data-field="proxy_address"][data-mid="${idx}"]`);
            const modeEl = container.querySelector(`select[data-field="proxy_mode"][data-mid="${idx}"]`);
            if (addrEl && modeEl) {
              await window.pywebview.api.update_machine(idx, {
                proxy_mode: modeEl.value,
                proxy_address: addrEl.value
              });
            }
            proxyStatusMap[idx] = 'Đang kiểm tra…';
            renderList(true);
            const res = await window.pywebview.api.test_proxy(idx);
            proxyStatusMap[idx] = (res && res.message) ? res.message : 'Lỗi kiểm tra';
            renderList(true);
          } else if (act === 'rename') {
            showModal({
              title: t('modal_rename_title'),
              desc: t('modal_rename_desc', { name: m.name }),
              inputVal: m.name,
              placeholder: t('create_name_lbl'),
              buttons: [
                { label: t('cancel'), cls: 'glass-pill' },
                {
                  label: t('modal_rename_save'),
                  cls: 'glass-btn-primary',
                  onClick: async (val) => {
                    if (val && val.trim()) {
                      await window.pywebview.api.rename_machine(idx, val.trim());
                      refreshState(true);
                    }
                  }
                }
              ]
            });
          } else if (act === 'delete') {
            showModal({
              title: t('modal_delete_title', { name: m.name }),
              desc: t('modal_delete_desc'),
              buttons: [
                { label: t('cancel'), cls: 'glass-pill' },
                {
                  label: t('modal_delete_confirm'),
                  cls: 'glass-btn-stop pill-btn',
                  onClick: async () => {
                    await window.pywebview.api.delete_machine(idx);
                    if (expandedIndex === idx) expandedIndex = null;
                    refreshState(true);
                  }
                }
              ]
            });
          }
          refreshState(true);
        });
      });

      // Inline Uninstall Apps panel listeners
      container.querySelectorAll('[data-uninst-close]').forEach(btn => {
        btn.addEventListener('click', (e) => {
          e.stopPropagation();
          const idx = Number(btn.getAttribute('data-uninst-close'));
          getUninstallPanel(idx).open = false;
          renderList(true);
        });
      });
      container.querySelectorAll('[data-uninst-refresh]').forEach(btn => {
        btn.addEventListener('click', (e) => {
          e.stopPropagation();
          loadUninstallApps(Number(btn.getAttribute('data-uninst-refresh')));
        });
      });
      container.querySelectorAll('[data-uninst-start]').forEach(btn => {
        btn.addEventListener('click', async (e) => {
          e.stopPropagation();
          const idx = Number(btn.getAttribute('data-uninst-start'));
          await window.pywebview.api.start_machine(idx, false);
          refreshState(true);
        });
      });
      container.querySelectorAll('[data-uninst-compact-only]').forEach(btn => {
        btn.addEventListener('click', async (e) => {
          e.stopPropagation();
          const idx = Number(btn.getAttribute('data-uninst-compact-only'));
          const p = getUninstallPanel(idx);
          p.feedbackError = false;
          p.feedback = 'Đang thu gọn đĩa ảo (.qcow2)…';
          compactStatusMap[idx] = p.feedback;
          renderList(true);
          const res = await window.pywebview.api.compact_machine(idx);
          p.feedback = (res && res.message) ? res.message : '';
          compactStatusMap[idx] = p.feedback;
          renderList(true);
          refreshState(true);
        });
      });
      container.querySelectorAll('[data-uninst-search]').forEach(inp => {
        inp.addEventListener('input', () => {
          const idx = Number(inp.getAttribute('data-uninst-search'));
          const p = getUninstallPanel(idx);
          p.search = inp.value;
          const pos = inp.selectionStart;
          renderList(true);
          const next = document.querySelector(`[data-uninst-search="${idx}"]`);
          if (next) { next.focus(); try { next.setSelectionRange(pos, pos); } catch (_) {} }
        });
      });
      container.querySelectorAll('[data-uninst-chk]').forEach(chk => {
        chk.addEventListener('change', () => {
          const idx = Number(chk.getAttribute('data-uninst-chk'));
          const pkg = chk.getAttribute('data-pkg');
          const p = getUninstallPanel(idx);
          const set = new Set(p.picked || []);
          if (chk.checked) set.add(pkg); else set.delete(pkg);
          p.picked = Array.from(set);
          renderList(true);
        });
      });
      container.querySelectorAll('[data-uninst-compact-chk]').forEach(chk => {
        chk.addEventListener('change', () => {
          const idx = Number(chk.getAttribute('data-uninst-compact-chk'));
          getUninstallPanel(idx).compactAfter = !!chk.checked;
        });
      });
      container.querySelectorAll('[data-uninst-one]').forEach(btn => {
        btn.addEventListener('click', (e) => {
          e.stopPropagation();
          const idx = Number(btn.getAttribute('data-uninst-one'));
          const pkg = btn.getAttribute('data-pkg');
          if (pkg) runInlineUninstall(idx, [pkg]);
        });
      });
      container.querySelectorAll('[data-uninst-selected]').forEach(btn => {
        btn.addEventListener('click', (e) => {
          e.stopPropagation();
          const idx = Number(btn.getAttribute('data-uninst-selected'));
          const p = getUninstallPanel(idx);
          if (p.picked && p.picked.length) runInlineUninstall(idx, p.picked.slice());
        });
      });
    }

    function syncCreateConfigForCategory() {
      const kind = catGroup(createCat);
      const isTv = kind === 'tv';
      const apiSeg = document.getElementById('createApiSeg');
      const apiTvLocked = document.getElementById('createApiTvLocked');
      if (isTv) {
        createApiLevel = 34;
        if (apiSeg) apiSeg.style.display = 'none';
        if (apiTvLocked) apiTvLocked.style.display = 'inline-flex';
      } else {
        if (apiSeg) apiSeg.style.display = '';
        if (apiTvLocked) apiTvLocked.style.display = 'none';
      }
      const btn34 = document.getElementById('btnApi34');
      const btn36 = document.getElementById('btnApi36');
      if (btn34 && btn36) {
        btn34.classList.toggle('is-active', createApiLevel === 34);
        btn36.classList.toggle('is-active', createApiLevel === 36);
        btn36.classList.toggle('is-api36', createApiLevel === 36);
        btn34.innerHTML = `<span>${createApiLevel === 34 ? '●' : '○'} Android 14</span>`;
        btn36.innerHTML = `<span>${createApiLevel === 36 ? '●' : '○'} Android 16</span>`;
      }
      const headerBadge = document.getElementById('createHeaderApiBadge');
      if (headerBadge) {
        headerBadge.classList.toggle('is-api36', !isTv && createApiLevel === 36);
        if (isTv) {
          headerBadge.textContent = 'Phiên bản Android 14 (TV)';
        } else if (createApiLevel === 36) {
          headerBadge.textContent = 'Phiên bản Android 16 (API 36 · Mới)';
        } else {
          headerBadge.textContent = 'Phiên bản Android 14 (API 34)';
        }
      }
      const apiStatusEl = document.getElementById('createApiStatus');
      if (apiStatusEl) {
        const has36 = !!(STATE && STATE.sdk_installed_36);
        if (!isTv && createApiLevel === 36) {
          apiStatusEl.style.display = 'block';
          apiStatusEl.style.color = has36 ? '#6ee7b7' : '#7dd3fc';
          apiStatusEl.textContent = has36
            ? '✓ Đã có sẵn ảnh Android 16 Google Play (0 MB tải thêm).'
            : '⬇ Chưa có trên máy — sẽ tự tải ảnh Android 16 (~1.8 GB) từ Google SDK khi bấm Tạo máy.';
        } else {
          apiStatusEl.style.display = 'none';
          apiStatusEl.textContent = '';
        }
      }
      const catHintEl = document.getElementById('createCatHint');
      if (catHintEl) {
        if (!isTv && createApiLevel === 36) {
          const has36 = !!(STATE && STATE.sdk_installed_36);
          catHintEl.textContent = has36
            ? 'Dùng chung ảnh Android 16 đã cài · 0 MB tải thêm'
            : 'Tự tải ảnh Android 16 chính chủ từ Google (~1.8 GB) lần đầu';
        } else {
          catHintEl.textContent = CAT_HINTS[createCat] || '';
        }
      }
      const profSel = document.getElementById('newProfile');
      const curProf = profSel.value || 'Mượt';
      profSel.innerHTML = profileOptionsHtml(createCat, curProf);
      document.getElementById('newProfileLabel').textContent = isTv ? 'Hiển thị & Hiệu năng TV' : (kind === 'tablet' ? 'Cấu hình Tablet' : 'Hiệu năng');
      const rootWrap = document.getElementById('newRootWrap');
      const rootBtn = document.getElementById('newToggleRoot');
      const rootLbl = document.getElementById('newRootLabel');
      const tvNote = document.getElementById('newTvRemoteNote');
      if (rootWrap && tvNote) {
        rootWrap.style.display = isTv ? 'none' : '';
        tvNote.style.display = isTv ? 'flex' : 'none';
      }
      const rootBlocked = isTv || createApiLevel !== 34;
      if (rootBlocked && newRootOn) {
        newRootOn = false;
        if (rootBtn) rootBtn.classList.remove('is-on');
      }
      if (rootBtn) rootBtn.disabled = rootBlocked;
      if (rootLbl) {
        rootLbl.textContent = (createApiLevel === 36 && !isTv) ? 'Root (chỉ Android 14)' : 'Bật Root sẵn';
        rootLbl.style.opacity = rootBlocked ? '0.55' : '1';
      }
      const stoSel = document.getElementById('newStorageGb');
      if (isTv && stoSel && Number(stoSel.value) > 32) {
        stoSel.value = '16';
      }
      const hintEl = document.getElementById('createConfigHint');
      if (hintEl) {
        const freeGb = createDriveFreeGb || (STATE && STATE.create_drive_free_gb) || 0;
        const drv = createDriveLabel || (STATE && STATE.create_drive_label) || '';
        const stoGb = Number((stoSel && stoSel.value) || 16);
        const needGb = stoGb * 1.22;
        if (freeGb > 0 && freeGb < needGb) {
          hintEl.classList.add('is-error');
          hintEl.textContent = `⚠ Ổ ${drv} hiện chỉ còn ${freeGb.toFixed(1)} GB trống — không đủ cho mức bộ nhớ trong ${stoGb} GB bạn đang chọn (giới hạn ổ cứng máy tính, không phải lỗi VietDroid). Hãy chọn 16 GB hoặc 32 GB (thực tế 8–16 GB đã dư dùng).`;
        } else {
          hintEl.classList.remove('is-error');
          const freeTxt = freeGb > 0 ? `Ổ ${drv} còn trống ${freeGb.toFixed(1)} GB · ` : '';
          hintEl.textContent = freeTxt + profileHintText(createCat, profSel.value);
        }
      }
    }

    function renderCreateCategories() {
      const cats = (CATALOG && CATALOG.categories) || (STATE && STATE.categories);
      if (!cats) return;
      const row = document.getElementById('createCatRow');
      row.innerHTML = cats.map(c => `
        <button data-cat="${c.id}" class="glass-pill ${c.id === createCat ? 'is-active' : ''}">${esc(c.label)} (${c.count})</button>
      `).join('');
      row.querySelectorAll('[data-cat]').forEach(b => {
        b.addEventListener('click', () => {
          createCat = b.dataset.cat;
          createModelId = '';
          renderCreateCategories();
          renderCreateModels();
          syncCreateConfigForCategory();
        });
      });
      syncCreateConfigForCategory();
      const models = (CATALOG && CATALOG.models) || [];
      const total = models.length || 122;
      document.getElementById('createCountBadge').textContent = `${total} dòng máy · Fake đầy đủ`;
    }

    function renderCreateModels() {
      const models = (CATALOG && CATALOG.models) || (STATE && STATE.models);
      if (!models) return;
      const isTv = catGroup(createCat) === 'tv';
      if (!isTv && createApiLevel === 36) {
        const has36 = !!(STATE && STATE.sdk_installed_36);
        document.getElementById('createCatHint').textContent = has36
          ? 'Dùng chung ảnh Android 16 đã cài · 0 MB tải thêm'
          : 'Tự tải ảnh Android 16 chính chủ từ Google (~1.8 GB) lần đầu';
      } else {
        document.getElementById('createCatHint').textContent = CAT_HINTS[createCat] || '';
      }
      const q = document.getElementById('modelSearch').value.trim().toLowerCase();
      const items = models.filter(m =>
        m.category === createCat && (!q || m.label.toLowerCase().includes(q) || m.manufacturer.toLowerCase().includes(q))
      );
      if (!items.some(m => m.id === createModelId)) {
        createModelId = items.length ? items[0].id : '';
      }
      const picked = items.find(m => m.id === createModelId);
      document.getElementById('pickedModelSummary').textContent = picked ? picked.label : '—';

      const grid = document.getElementById('createModelGrid');
      grid.innerHTML = items.map(item => {
        const sel = item.id === createModelId;
        return `
          <button data-model-id="${esc(item.id)}" class="glass-card model-item ${sel ? 'is-expanded' : ''}">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;">
              <span style="font-size:12.5px;font-weight:600;color:#ffffff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(item.name)}</span>
              ${sel ? '<span style="font-size:10.5px;color:#7dd3fc;font-weight:700;flex-shrink:0;">✓ Chọn</span>' : ''}
            </div>
            <div style="font-size:11px;color:#94a3b8;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:2px;">
              ${esc(item.manufacturer)}${item.code ? ' · ' + esc(item.code) : ''} · ${item.width}×${item.height}
            </div>
          </button>
        `;
      }).join('');

      grid.querySelectorAll('[data-model-id]').forEach(btn => {
        btn.addEventListener('click', () => {
          createModelId = btn.dataset.modelId;
          renderCreateModels();
        });
      });
    }

    let refreshing = false;
    async function refreshState(force) {
      if (!window.pywebview || !window.pywebview.api || refreshing) return;
      refreshing = true;
      try {
        if (!CATALOG) {
          CATALOG = await window.pywebview.api.get_catalog();
        }
        STATE = await window.pywebview.api.get_state();
        if (expandedIndex === null && STATE.machines && STATE.machines.length === 1) {
          expandedIndex = STATE.machines[0].index;
        }
        renderBanner();
        renderList(force);
        if (STATE.pending_update_prompt) {
          const rel = STATE.pending_update_prompt;
          await window.pywebview.api.ack_update_prompt(rel.version);
          showModal({
            title: `Có phiên bản VietDroid mới: ${rel.version}`,
            desc: (rel.notes || 'Đã có bản cập nhật mới với nhiều cải tiến và sửa lỗi.') + '\n\nBạn có muốn tải và cập nhật ngay không?',
            buttons: [
              { label: 'Để sau', cls: 'glass-pill' },
              {
                label: 'Cập nhật ngay',
                cls: 'glass-btn-primary',
                onClick: () => window.pywebview.api.install_update()
              }
            ]
          });
        }
      } catch (err) {
        console.error(err);
      } finally {
        refreshing = false;
      }
    }

    // Static event listeners
    document.getElementById('btnToggleSlide').addEventListener('click', () => setSlide(!isCreateSlide));
    document.getElementById('btnCreateBack').addEventListener('click', () => setSlide(false));
    document.getElementById('btnCancelCreate').addEventListener('click', () => setSlide(false));
    document.getElementById('btnBannerClose').addEventListener('click', async () => {
      await window.pywebview.api.clear_notice();
      refreshState(true);
    });
    document.getElementById('btnImportBackup').addEventListener('click', async () => {
      await window.pywebview.api.import_machine();
      refreshState(true);
    });
    document.getElementById('btnPickSdk').addEventListener('click', async () => {
      await window.pywebview.api.pick_sdk();
      refreshState(true);
    });
    document.getElementById('btnOpenLog').addEventListener('click', async () => {
      await window.pywebview.api.open_log(expandedIndex || 0);
    });
    document.getElementById('btnOpenGuide').addEventListener('click', async () => {
      await window.pywebview.api.open_guide();
    });
    document.getElementById('btnCheckUpdate').addEventListener('click', async () => {
      await window.pywebview.api.check_updates_manual();
      refreshState(true);
    });
    document.getElementById('linkWebsite').addEventListener('click', async (e) => {
      e.preventDefault();
      await window.pywebview.api.open_website();
    });
    document.getElementById('linkDonate').addEventListener('click', async (e) => {
      e.preventDefault();
      await window.pywebview.api.open_url('https://vietdroid.com/donate/');
    });

    document.querySelectorAll('#filterBar button').forEach(btn => {
      btn.addEventListener('click', () => {
        activeFilter = btn.dataset.filter;
        document.querySelectorAll('#filterBar button').forEach(b => b.classList.toggle('is-active', b === btn));
        renderList(true);
      });
    });
    document.getElementById('machineSearch').addEventListener('input', (e) => {
      searchText = e.target.value;
      renderList(true);
    });
    document.getElementById('modelSearch').addEventListener('input', () => renderCreateModels());
    document.getElementById('newProfile').addEventListener('change', () => syncCreateConfigForCategory());
    document.getElementById('newStorageGb').addEventListener('change', () => syncCreateConfigForCategory());

    document.getElementById('newToggleAudio').addEventListener('click', () => {
      newAudioOn = !newAudioOn;
      document.getElementById('newToggleAudio').classList.toggle('is-on', newAudioOn);
    });
    document.getElementById('newToggleRoot').addEventListener('click', () => {
      if (createApiLevel !== 34 || catGroup(createCat) === 'tv') return;
      newRootOn = !newRootOn;
      document.getElementById('newToggleRoot').classList.toggle('is-on', newRootOn);
    });
    ['btnApi34', 'btnApi36'].forEach(id => {
      const el = document.getElementById(id);
      if (el) {
        el.addEventListener('click', () => {
          createApiLevel = Number(el.dataset.api || 34);
          syncCreateConfigForCategory();
        });
      }
    });
    document.getElementById('btnPickCreateLoc').addEventListener('click', async () => {
      const picked = await window.pywebview.api.pick_create_location();
      if (picked && typeof picked === 'object' && picked.path) {
        createLocation = picked.path;
        createDriveLabel = picked.drive_label || '';
        createDriveFreeGb = picked.drive_free_gb || 0;
        document.getElementById('createLocText').textContent = createLocation;
        syncCreateConfigForCategory();
      } else if (typeof picked === 'string' && picked) {
        createLocation = picked;
        document.getElementById('createLocText').textContent = picked;
        syncCreateConfigForCategory();
      }
    });
    document.getElementById('btnConfirmCreate').addEventListener('click', async () => {
      if (!createModelId) return;
      const payload = {
        name: document.getElementById('newMachineName').value.trim(),
        model_id: createModelId,
        api_level: (catGroup(createCat) === 'tv') ? 34 : createApiLevel,
        profile: document.getElementById('newProfile').value,
        graphics: document.getElementById('newGraphics').value,
        storage_gb: Number(document.getElementById('newStorageGb').value || 16),
        audio: newAudioOn,
        root_mode: (createApiLevel === 34 && catGroup(createCat) !== 'tv') ? newRootOn : false,
        proxy_mode: document.getElementById('newProxyMode').value,
        proxy_address: document.getElementById('newProxyAddr').value.trim(),
        avd_home: createLocation
      };
      const res = await window.pywebview.api.create_machine(payload);
      if (res && res.ok) {
        expandedIndex = res.index;
        setSlide(false);
        refreshState(true);
      } else if (res && res.error) {
        showModal({ title: 'Không tạo được máy', desc: res.error, buttons: [{ label: 'Đóng', cls: 'glass-btn-primary' }] });
      }
    });

    // v20 Header Controls: Language, Arrange Grid, Multi-Sync, Macro Recorder, MCP Server, Batch Bar
    document.getElementById('langSelect').addEventListener('change', async (e) => {
      const code = e.target.value;
      const bundle = await window.pywebview.api.set_language(code);
      if (bundle && bundle.strings) {
        I18N = bundle;
        applyStaticI18n();
        renderList(true);
      }
    });

    document.getElementById('btnArrangeWindows').addEventListener('click', async (e) => {
      const mode = e.shiftKey ? 'cascade' : 'grid';
      await window.pywebview.api.arrange_windows(mode);
      refreshState(true);
    });

    function openSyncModal(defaultMasterId) {
      const running = (STATE && STATE.machines || []).filter(m => m.running && m.booted);
      const syncState = (STATE && STATE.multi_sync) || {};
      if (syncState.active) {
        showModal({
          title: t('sync_title'),
          desc: `Đang đồng bộ từ Máy #${syncState.master_id} sang ${(syncState.slave_ids || []).length} máy phụ (trễ ngẫu nhiên 0–${syncState.random_delay_ms}ms, lệch ±${syncState.random_jitter_px}px).`,
          buttons: [
            { label: t('close'), cls: 'glass-pill' },
            { label: t('sync_btn_stop'), cls: 'glass-btn-stop pill-btn', onClick: async () => { await window.pywebview.api.sync_stop(); refreshState(true); } }
          ]
        });
        return;
      }
      if (running.length < 2) {
        showModal({ title: t('sync_title'), desc: 'Cần ít nhất 2 máy ảo đang chạy sẵn sàng để bật Đồng bộ thao tác nhiều máy.', buttons: [{ label: t('close'), cls: 'glass-btn-primary' }] });
        return;
      }
      const bodyHtml = `
        <div class="field-block">
          <label class="field-label">${esc(t('sync_master'))}</label>
          <select id="syncMasterSel" class="glass-input">${running.map(m => `<option value="${m.index}" ${m.index === defaultMasterId ? 'selected' : ''}>${esc(m.name)} (${esc(m.resolution)})</option>`).join('')}</select>
        </div>
        <div class="field-block">
          <label class="field-label">${esc(t('sync_slaves'))}</label>
          <div id="syncSlaveList" class="check-list"></div>
        </div>
        <div class="two-col">
          <div class="field-block">
            <label class="field-label">${esc(t('sync_delay'))}</label>
            <input id="syncDelayInp" type="number" min="0" max="1500" value="60" class="glass-input">
          </div>
          <div class="field-block">
            <label class="field-label">${esc(t('sync_jitter'))}</label>
            <input id="syncJitterInp" type="number" min="0" max="15" value="2" class="glass-input">
          </div>
        </div>
        <div id="syncWarnArea"></div>
      `;
      function renderSlaves(slot) {
        const masterId = Number(slot.querySelector('#syncMasterSel').value);
        const listEl = slot.querySelector('#syncSlaveList');
        listEl.innerHTML = running.filter(m => m.index !== masterId).map(m =>
          `<label class="check-item"><span><input type="checkbox" class="row-chk" data-slave="${m.index}" checked> ${esc(m.name)}</span><span style="color:#94a3b8;font-size:11px;">${esc(m.resolution)}</span></label>`
        ).join('');
        slot.querySelector('#syncWarnArea').innerHTML = '';
      }
      async function launchSync(slot, forceAll) {
        const masterId = Number(slot.querySelector('#syncMasterSel').value);
        const slaves = Array.from(slot.querySelectorAll('[data-slave]:checked')).map(el => Number(el.dataset.slave));
        const delayMs = Number(slot.querySelector('#syncDelayInp').value || 0);
        const jitterPx = Number(slot.querySelector('#syncJitterInp').value || 0);
        if (!slaves.length) return;
        if (!forceAll) {
          const chk = await window.pywebview.api.sync_check(masterId, slaves);
          if (chk && !chk.ok && (chk.mismatches || []).length) {
            const rows = chk.mismatches.map(mm =>
              `• <strong>${esc(mm.name)}</strong>: ${mm.reason === 'orientation' ? `khác hướng (${mm.slave_orient} vs ${mm.master_orient})` : `lệch tỷ lệ ${mm.diff_pct}% (${mm.slave_ratio} vs ${mm.master_ratio})`}`
            ).join('<br>');
            slot.querySelector('#syncWarnArea').innerHTML = `
              <div class="sync-warn-box">
                <div style="font-weight:700;margin-bottom:4px;">⚠ ${esc(t('sync_warn_mismatch'))}</div>
                <div>${rows}</div>
                <div style="display:flex;gap:8px;margin-top:8px;flex-wrap:wrap;">
                  ${(chk.matched_ids || []).length ? `<button id="btnSyncMatched" class="glass-btn-primary" style="padding:5px 10px;font-size:11.5px;">${esc(t('sync_btn_matched_only'))} (${chk.matched_ids.length})</button>` : ''}
                  <button id="btnSyncForceAll" class="glass-pill" style="padding:5px 10px;font-size:11.5px;color:#fde68a;">${esc(t('sync_btn_all'))}</button>
                </div>
              </div>`;
            const b1 = slot.querySelector('#btnSyncMatched');
            if (b1) b1.onclick = async () => {
              await window.pywebview.api.sync_start(masterId, chk.matched_ids, delayMs, jitterPx);
              document.getElementById('modalBackdrop').classList.remove('is-open');
              refreshState(true);
            };
            const b2 = slot.querySelector('#btnSyncForceAll');
            if (b2) b2.onclick = async () => {
              await window.pywebview.api.sync_start(masterId, slaves, delayMs, jitterPx);
              document.getElementById('modalBackdrop').classList.remove('is-open');
              refreshState(true);
            };
            return;
          }
        }
        await window.pywebview.api.sync_start(masterId, slaves, delayMs, jitterPx);
        document.getElementById('modalBackdrop').classList.remove('is-open');
        refreshState(true);
      }
      showModal({
        title: t('sync_title'),
        wide: true,
        bodyHtml,
        onMount: (slot) => {
          renderSlaves(slot);
          slot.querySelector('#syncMasterSel').addEventListener('change', () => renderSlaves(slot));
        },
        buttons: [
          { label: t('cancel'), cls: 'glass-pill' },
          { label: t('sync_btn_start'), cls: 'glass-btn-primary', keepOpen: true, onClick: (_v, slot) => launchSync(slot, false) }
        ]
      });
    }

    async function openMacroModal(defaultVmId) {
      const mState = await window.pywebview.api.macro_status();
      const running = (STATE && STATE.machines || []).filter(m => m.running && m.booted);
      const saved = (mState && mState.macros) || [];
      const bodyHtml = `
        <div class="drawer-left-card">
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
            <select id="macroRecVm" class="glass-input" style="flex:1;">${running.length ? running.map(m => `<option value="${m.index}" ${m.index === defaultVmId ? 'selected' : ''}>${esc(m.name)}</option>`).join('') : '<option value="0">— Chưa có máy đang chạy —</option>'}</select>
            ${mState && mState.recording
              ? `<input id="macroSaveName" type="text" class="glass-input" style="flex:1;" placeholder="${esc(t('macro_name_placeholder'))}"><button id="btnMacroStopRec" class="glass-btn-stop pill-btn">${esc(t('macro_stop_rec'))} (${mState.recorded_events})</button>`
              : `<button id="btnMacroStartRec" class="glass-btn-primary" ${running.length ? '' : 'disabled'}>${esc(t('macro_record'))}</button>`}
          </div>
          ${mState && mState.playing ? `<div style="display:flex;justify-content:space-between;align-items:center;font-size:12px;color:#6ee7b7;"><span>▶ Đang chạy nền "${esc(mState.playing_name)}" trên ${(mState.playing_targets || []).length} máy (không chiếm chuột PC)</span><button id="btnMacroStopPlay" class="glass-btn-stop pill-btn">${esc(t('macro_stop_play'))}</button></div>` : ''}
        </div>
        <div class="two-col">
          <div class="field-block"><label class="field-label">${esc(t('macro_loops'))}</label><input id="macroLoops" type="number" min="0" value="1" class="glass-input"></div>
          <div class="field-block"><label class="field-label">${esc(t('sync_delay'))}</label><input id="macroDelay" type="number" min="0" max="1500" value="50" class="glass-input"></div>
        </div>
        <div class="check-list">
          ${saved.length ? saved.map(mc => `
            <div class="check-item" style="padding:4px 2px;border-bottom:1px solid rgba(255,255,255,0.06);">
              <div><strong>${esc(mc.name)}</strong> <span style="color:#94a3b8;font-size:11px;">(${mc.events_count} bước · ${mc.duration_s}s)</span></div>
              <div style="display:flex;gap:5px;">
                <button data-mplay-one="${esc(mc.id)}" class="glass-pill" style="padding:3px 8px;font-size:11px;color:#6ee7b7;" ${running.length ? '' : 'disabled'}>${esc(t('macro_play_one'))}</button>
                <button data-mplay-all="${esc(mc.id)}" class="glass-pill" style="padding:3px 8px;font-size:11px;color:#bae6fd;" ${running.length ? '' : 'disabled'}>${esc(t('macro_play_multi'))}</button>
                <button data-mdel="${esc(mc.id)}" class="glass-pill" style="padding:3px 7px;font-size:11px;color:#fca5a5;">✕</button>
              </div>
            </div>`).join('') : '<div style="text-align:center;color:#94a3b8;padding:12px;">Chưa có kịch bản Macro nào. Chọn máy đang chạy rồi bấm Bắt đầu ghi!</div>'}
        </div>`;
      showModal({
        title: t('macro_title'),
        wide: true,
        bodyHtml,
        onMount: (slot) => {
          const bRec = slot.querySelector('#btnMacroStartRec');
          if (bRec) bRec.onclick = async () => {
            await window.pywebview.api.macro_record_start(Number(slot.querySelector('#macroRecVm').value));
            document.getElementById('modalBackdrop').classList.remove('is-open');
            refreshState(true);
          };
          const bStopRec = slot.querySelector('#btnMacroStopRec');
          if (bStopRec) bStopRec.onclick = async () => {
            const nm = (slot.querySelector('#macroSaveName').value || '').trim() || `Macro ${new Date().toLocaleTimeString()}`;
            await window.pywebview.api.macro_record_stop(nm);
            document.getElementById('modalBackdrop').classList.remove('is-open');
            refreshState(true);
          };
          const bStopPlay = slot.querySelector('#btnMacroStopPlay');
          if (bStopPlay) bStopPlay.onclick = async () => {
            await window.pywebview.api.macro_stop();
            document.getElementById('modalBackdrop').classList.remove('is-open');
            refreshState(true);
          };
          slot.querySelectorAll('[data-mplay-one]').forEach(b => {
            b.onclick = async () => {
              const targetId = Number(slot.querySelector('#macroRecVm').value);
              const loops = Number(slot.querySelector('#macroLoops').value || 1);
              const delayMs = Number(slot.querySelector('#macroDelay').value || 40);
              await window.pywebview.api.macro_play(b.dataset.mplayOne, [targetId], loops, delayMs, 2);
              document.getElementById('modalBackdrop').classList.remove('is-open');
              refreshState(true);
            };
          });
          slot.querySelectorAll('[data-mplay-all]').forEach(b => {
            b.onclick = async () => {
              const ids = selectedIds.size > 0
                ? running.filter(m => selectedIds.has(m.index)).map(m => m.index)
                : running.map(m => m.index);
              const loops = Number(slot.querySelector('#macroLoops').value || 1);
              const delayMs = Number(slot.querySelector('#macroDelay').value || 50);
              await window.pywebview.api.macro_play(b.dataset.mplayAll, ids.length ? ids : running.map(m => m.index), loops, delayMs, 2);
              document.getElementById('modalBackdrop').classList.remove('is-open');
              refreshState(true);
            };
          });
          slot.querySelectorAll('[data-mdel]').forEach(b => {
            b.onclick = async () => {
              await window.pywebview.api.macro_delete(b.dataset.mdel);
              document.getElementById('modalBackdrop').classList.remove('is-open');
              refreshState(true);
            };
          });
        },
        buttons: [{ label: t('close'), cls: 'glass-pill' }]
      });
    }

    async function openMcpModal(vmId) {
      const cfg = await window.pywebview.api.mcp_config();
      const vm = (STATE && STATE.machines || []).find(item => item.index === vmId);
      const isEnabledForVm = vm ? !!vm.mcp_enabled : !!cfg.running;
      const vmHint = vm
        ? `<div style="font-size:12px;color:#7dd3fc;padding:7px 10px;border-radius:10px;background:rgba(14,165,233,0.12);border:1px solid rgba(56,189,248,0.28);">${esc(t('mcp_vm_hint', { name: vm.name, id: vm.index }))}</div>`
        : '';
      const toggleTitle = vm ? t('mcp_vm_toggle', { name: vm.name }) : t('mcp_enable');
      const toggleSub = vm
        ? (isEnabledForVm ? t('mcp_vm_on', { url: cfg.url }) : t('mcp_vm_off'))
        : (cfg.running ? cfg.url : t('proxy_off'));
      const bodyHtml = `
        ${vmHint}
        <div class="toggle-row" style="padding:8px 10px;border-radius:12px;background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.1);">
          <div>
            <div class="toggle-title">${esc(toggleTitle)}</div>
            <div class="toggle-sub">${esc(toggleSub)}</div>
          </div>
          <button id="btnToggleMcpHttp" type="button" class="toggle-track ${isEnabledForVm ? 'is-on' : ''}"><span class="toggle-thumb"></span></button>
        </div>
        <div class="field-block">
          <label class="field-label">${esc(t('mcp_stdio_lbl'))}</label>
          <div class="code-box">${esc(cfg.stdio_json)}</div>
        </div>
        <div class="field-block">
          <label class="field-label">${esc(t('mcp_http_lbl'))}</label>
          <div class="code-box">${esc(cfg.http_json)}</div>
        </div>`;
      showModal({
        title: t('mcp_title'),
        desc: t('mcp_desc'),
        wide: true,
        bodyHtml,
        onMount: (slot) => {
          slot.querySelector('#btnToggleMcpHttp').onclick = async () => {
            if (vm) {
              await window.pywebview.api.mcp_toggle_machine(vm.index, !vm.mcp_enabled);
            } else {
              await window.pywebview.api.mcp_toggle(!cfg.running);
            }
            await refreshState(true);
            openMcpModal(vmId);
          };
        },
        buttons: [
          { label: t('mcp_copy_stdio'), cls: 'glass-pill', keepOpen: true, onClick: () => { navigator.clipboard && navigator.clipboard.writeText(cfg.stdio_json); } },
          { label: t('mcp_copy_http'), cls: 'glass-pill', keepOpen: true, onClick: () => { navigator.clipboard && navigator.clipboard.writeText(cfg.http_json); } },
          { label: t('close'), cls: 'glass-btn-primary' }
        ]
      });
    }

    // Batch Action Bar listeners
    document.getElementById('batchSelectAll').addEventListener('change', (e) => {
      const machines = (STATE && STATE.machines) || [];
      const qPre = searchText.trim().toLowerCase();
      const visible = machines.filter(m => {
        const okCat = activeFilter === 'all' || catGroup(m.category) === activeFilter;
        const okTag = !activeTag || (m.tags || []).includes(activeTag);
        const okQ = !qPre || m.name.toLowerCase().includes(qPre) || m.model_label.toLowerCase().includes(qPre) || (m.tags || []).some(tg => tg.toLowerCase().includes(qPre));
        return okCat && okTag && okQ;
      });
      if (e.target.checked) {
        visible.forEach(m => selectedIds.add(m.index));
      } else {
        selectedIds.clear();
      }
      renderList(true);
    });
    document.getElementById('btnBatchClear').addEventListener('click', () => { selectedIds.clear(); renderList(true); });
    document.getElementById('btnBatchStart').addEventListener('click', async () => {
      await window.pywebview.api.batch_action('start', Array.from(selectedIds), { stagger_s: 5 });
      refreshState(true);
    });
    document.getElementById('btnBatchStop').addEventListener('click', async () => {
      await window.pywebview.api.batch_action('stop', Array.from(selectedIds), {});
      refreshState(true);
    });
    document.getElementById('btnBatchApk').addEventListener('click', async () => {
      await window.pywebview.api.batch_action('install_apk', Array.from(selectedIds), {});
      refreshState(true);
    });
    document.getElementById('btnBatchRam').addEventListener('click', async () => {
      await window.pywebview.api.batch_action('clean_ram', Array.from(selectedIds), {});
      refreshState(true);
    });
    document.getElementById('btnBatchTag').addEventListener('click', () => {
      showModal({
        title: t('batch_tag'),
        desc: `Gắn nhãn/nhóm cho ${selectedIds.size} máy đang chọn (cách nhau dấu phẩy):`,
        inputVal: '',
        placeholder: 'Shopee, Game, Zalo',
        buttons: [
          { label: t('cancel'), cls: 'glass-pill' },
          { label: t('save'), cls: 'glass-btn-primary', onClick: async (val) => {
            await window.pywebview.api.batch_action('set_tags', Array.from(selectedIds), { tags_csv: val });
            refreshState(true);
          } }
        ]
      });
    });
    document.getElementById('btnBatchProxy').addEventListener('click', () => {
      const bodyHtml = `
        <div class="field-block">
          <label class="field-label">Loại Proxy</label>
          <select id="batchProxyMode" class="glass-input"><option value="http">HTTP</option><option value="socks5">SOCKS5</option><option value="none">Tắt Proxy tất cả</option></select>
        </div>
        <div class="field-block">
          <label class="field-label">Danh sách Proxy (mỗi dòng 1 proxy — tự chia đều cho ${selectedIds.size} máy)</label>
          <textarea id="batchProxyLines" rows="6" class="glass-input" style="width:100%;font-family:Consolas,monospace;" placeholder="1.2.3.4:8080:user:pass\n5.6.7.8:1080:user:pass"></textarea>
        </div>`;
      showModal({
        title: t('batch_proxy'),
        wide: true,
        bodyHtml,
        buttons: [
          { label: t('cancel'), cls: 'glass-pill' },
          { label: t('save'), cls: 'glass-btn-primary', onClick: async (_v, slot) => {
            const mode = slot.querySelector('#batchProxyMode').value;
            const lines = (slot.querySelector('#batchProxyLines').value || '').split(/\r?\n/).map(s => s.trim()).filter(Boolean);
            await window.pywebview.api.batch_action('assign_proxies', Array.from(selectedIds), { mode, lines });
            refreshState(true);
          } }
        ]
      });
    });

    window.addEventListener('pywebviewready', async () => {
      try {
        const bundle = await window.pywebview.api.get_i18n();
        if (bundle && bundle.strings) { I18N = bundle; applyStaticI18n(); }
      } catch (e) {}
      refreshState(true);
      setInterval(() => { if (!document.hidden) refreshState(false); }, 2000);
    });
  </script>
</body>
</html>
'''


class LiquidGlassBridge:
    """Thread-safe bridge between Liquid Glass WebView UI and VietDroid core backend."""

    def __init__(self, core, requested_machine=None, auto_setup=False, launch_monitor=None):
        self.core = core
        self.window = None
        self.launch_monitor = launch_monitor
        self.lock = threading.RLock()
        self.work = concurrent.futures.ThreadPoolExecutor(max_workers=6)
        self.sdk = core.find_sdk()
        self.machines, self.next_index, self.deleting = core.load_machines(self.sdk)
        self.analytics = core.AppAnalytics(core.DATA, core.APP_VERSION)
        self.keymapper = keymapper.KeymapManager(
            core.DATA,
            on_action_msg=self._set_action_msg,
            screenshots_dir=core.SCREENSHOTS_DIR,
        )
        self.multi_sync = core.multi_sync.MultiSyncController()
        self.macros = core.multi_sync.MacroManager(core.DATA / 'macros')
        self.clipboard_svc = core.ClipboardSyncService(lambda: list(self.machines))
        self.mcp_http = core.mcp_server.LocalMcpHttpServer(self, server_version=core.APP_VERSION)
        self._webcams_cache = None
        self.notice = None
        self.sdk_setup_active = False
        self.sdk_setup_title = ''
        self.sdk_setup_detail = ''
        self.sdk_setup_percent = 0.0
        self.sdk_setup_cancel = threading.Event()
        self.update_release = None
        self.pending_update_prompt = None
        self.update_prompted_version = None
        self.update_installer = None
        self.closing = False
        self.stop_poll = threading.Event()
        self.ui_ready_event = threading.Event()
        self.webview_failed = False
        self._disk_cache = {}
        self._ram_cache = {}
        self._compact_msg = {}
        self._action_msg = {}
        self.requested_machine = requested_machine
        self.auto_setup = auto_setup

        self.models_catalog = [
            {
                'id': model_id,
                'name': m.name,
                'code': m.code,
                'label': m.label,
                'manufacturer': m.manufacturer,
                'category': m.category,
                'width': m.width,
                'height': m.height,
            }
            for model_id, m in core.DEVICE_MODELS.items()
        ]
        self.categories_catalog = [
            {
                'id': cid,
                'label': clabel,
                'count': sum(1 for m in core.DEVICE_MODELS.values() if m.category == cid),
            }
            for cid, clabel in core.DEVICE_CATEGORIES
        ]

    def attach_window(self, window):
        self.window = window

    def start_background_services(self):
        if self.core.IS_WINDOWS:
            threading.Thread(target=self._enforce_host_window_center, daemon=True).start()
            threading.Thread(target=self._webview_health_watchdog, daemon=True).start()
        threading.Thread(
            target=lambda: self.analytics.track(
                'app_open',
                weak_host=self.core.is_weak_host(),
                machine_count=len(self.machines),
                sdk_installed=self.core.Android(self.sdk).installed,
                installed_build=self.core.Window.find_uninstaller() is not None,
            ),
            daemon=True,
        ).start()
        threading.Thread(target=self._disk_scan_loop, daemon=True).start()
        threading.Thread(target=self._poll_loop, daemon=True).start()
        if any(getattr(m, 'mcp_enabled', False) for m in self.machines):
            with contextlib.suppress(Exception):
                self.mcp_http.start()
        if self.auto_setup and not self.core.Android(self.sdk).installed:
            threading.Thread(target=self._start_sdk_setup, args=(True, 'playstore'), daemon=True).start()
        elif self.requested_machine is not None:
            threading.Thread(target=self._open_requested, args=(self.requested_machine,), daemon=True).start()
        threading.Timer(2.5, lambda: self._check_updates(silent=True)).start()

    def _host_hwnd(self):
        """Find this process's own VietDroid HWND via pure Win32 EnumWindows (never touch WinForms .native cross-thread)."""
        if not self.core.IS_WINDOWS:
            return 0
        cached = getattr(self, '_cached_host_hwnd', 0)
        if cached and self.core.USER32.IsWindow(cached):
            return cached
        my_pid = os.getpid()
        found = [0]
        enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, self.core.wintypes.HWND, self.core.wintypes.LPARAM)

        def _cb(hwnd, _lp):
            if not self.core.USER32.IsWindowVisible(hwnd):
                return True
            pid = self.core.wintypes.DWORD(0)
            self.core.USER32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value != my_pid:
                return True
            buf = ctypes.create_unicode_buffer(64)
            self.core.USER32.GetWindowTextW(hwnd, buf, len(buf))
            if buf.value == 'VietDroid':
                found[0] = int(hwnd)
                return False
            return True

        with contextlib.suppress(Exception):
            self.core.USER32.EnumWindows(enum_proc(_cb), 0)
        if found[0]:
            self._cached_host_hwnd = found[0]
        return found[0]

    def _host_work_area(self):
        if self.core.IS_WINDOWS:
            hwnd = self._host_hwnd()
            mon = (self.core.display_monitor(hwnd) if hwnd else None) or self.launch_monitor or self.core.display_monitor(None)
            if mon:
                info = self.core.MonitorInfo(ctypes.sizeof(self.core.MonitorInfo))
                if self.core.USER32.GetMonitorInfoW(mon, ctypes.byref(info)):
                    return info.work
        return _current_work_area(self.core)

    def _enforce_host_window_center(self):
        """Center the actual WinForms HWND on the launch monitor using true physical pixels (mixed-DPI safe)."""
        if not self.core.IS_WINDOWS:
            return
        target_mon = self.launch_monitor or self.core.display_monitor(None)
        for delay in (0.05, 0.25, 0.55, 1.0):
            time.sleep(delay)
            if self.closing:
                return
            try:
                hwnd = self._host_hwnd()
                if not hwnd or not self.core.USER32.IsWindowVisible(hwnd) or self.core.USER32.IsIconic(hwnd):
                    continue
                rect = self.core.wintypes.RECT()
                if not self.core.USER32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    continue
                w = int(rect.right - rect.left)
                h = int(rect.bottom - rect.top)
                if w < 400 or h < 300:
                    continue
                mon = target_mon or self.core.display_monitor(hwnd)
                area = None
                if mon:
                    info = self.core.MonitorInfo(ctypes.sizeof(self.core.MonitorInfo))
                    if self.core.USER32.GetMonitorInfoW(mon, ctypes.byref(info)):
                        area = info.work
                if area is None:
                    area = _current_work_area(self.core)
                if area is None:
                    continue
                cx, cy = self.core.centered_position(area, w, h)
                if abs(rect.left - cx) > 2 or abs(rect.top - cy) > 2:
                    self.core.USER32.SetWindowPos(hwnd, None, int(cx), int(cy), 0, 0, 0x4015)
            except Exception:
                pass

    def _disk_scan_loop(self):
        while not self.closing:
            with self.lock:
                snapshot = list(self.machines)
            # Defer heavy disk walks while a VM is actively booting so SSD/HDD I/O stays 100% free
            if not any(m.running and not m.booted for m in snapshot):
                for m in snapshot:
                    if self.closing:
                        return
                    used = m.disk_usage_bytes()
                    with self.lock:
                        self._disk_cache[m.index] = (time.monotonic(), used)
            if self.stop_poll.wait(60.0):
                break

    def _webview_health_watchdog(self):
        """If Edge WebView2 fails silently (blank #070b14 window) for 8s on Windows, close cleanly so Tkinter fallback runs."""
        if not self.core.IS_WINDOWS:
            return
        if self.ui_ready_event.wait(8.0):
            return
        if self.closing or self.ui_ready_event.is_set():
            return
        self.webview_failed = True
        with contextlib.suppress(OSError):
            log_dir = self.core.DATA / 'logs'
            log_dir.mkdir(parents=True, exist_ok=True)
            (log_dir / 'liquid-ui-error.log').write_text(
                'WebView2 did not signal pywebviewready within 8.0s; falling back to legacy Tkinter UI.\n',
                encoding='utf-8',
            )
        hwnd = self._host_hwnd()
        if hwnd:
            with contextlib.suppress(Exception):
                self.core.USER32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE (pure Win32 async, never window.destroy)

    def get_catalog(self):
        self.ui_ready_event.set()
        return {
            'models': self.models_catalog,
            'categories': self.categories_catalog,
        }

    def _open_requested(self, index):
        time.sleep(0.4)
        self.start_machine(index, False)

    def _find_machine(self, index):
        for m in self.machines:
            if m.index == index:
                return m
        return None

    def _save_machines(self):
        data = {
            'next_index': self.next_index,
            'deleting': sorted(self.deleting),
            'machines': [m.settings() for m in self.machines],
        }
        deleting_names = {
            str(idx): entry.name
            for idx, entry in self.deleting.items()
            if entry.name != f'Máy {idx}'
        }
        if deleting_names:
            data['deleting_names'] = deleting_names
        deleting_storage = {
            str(idx): {
                'avd_home': str(entry.home),
                'key': entry.key,
                **({'api_level': entry.api_level} if getattr(entry, 'api_level', 34) != 34 else {}),
            }
            for idx, entry in self.deleting.items()
            if entry.home != self.core.AVDS or getattr(entry, 'api_level', 34) != 34
        }
        if deleting_storage:
            data['deleting_storage'] = deleting_storage
        self.core.write_text(self.core.MACHINES, json.dumps(data, ensure_ascii=False, indent=2))

    def _set_notice(self, title, text, action_label=None, action_id=None):
        with self.lock:
            self.notice = {
                'title': title,
                'text': text,
                'action_label': action_label,
                'action_id': action_id,
            }

    def clear_notice(self):
        with self.lock:
            self.notice = None
        return {'ok': True}

    def run_banner_action(self, action_id):
        if action_id == 'install_update':
            return self.install_update()
        if action_id == 'setup_sdk':
            threading.Thread(target=self._start_sdk_setup, args=(False, 'playstore'), daemon=True).start()
        elif action_id == 'fix_whpx':
            self._set_notice(
                'Đang chuẩn bị bật ảo hóa Windows…',
                'Đang tải gói dự phòng Google AEHD (~172 KB) và mở cửa sổ quyền Admin — vui lòng chọn Yes khi Windows hỏi.',
            )

            def _whpx_worker():
                ok, msg = self.core.launch_windows_whpx_fix()
                self._set_notice(
                    'Đang bật ảo hóa Windows (WHPX / AEHD)' if ok else 'Chưa bật được ảo hóa Windows',
                    msg,
                    action_label='📖 Xem hướng dẫn',
                    action_id='open_whpx_guide',
                )

            threading.Thread(target=_whpx_worker, daemon=True).start()
            return {'ok': True}
        elif action_id == 'open_whpx_guide':
            with contextlib.suppress(Exception):
                webbrowser.open('https://vietdroid.com/va-loi/windows/loi-ao-hoa-whpx/')
        return {'ok': True}

    def _is_sdk_installed(self):
        return (
            (self.sdk / 'emulator' / f'emulator{self.core.EXE_SUFFIX}').is_file()
            and (self.sdk / 'platform-tools' / f'adb{self.core.EXE_SUFFIX}').is_file()
            and (self.sdk / self.core.IMAGE / 'system.img').is_file()
        )

    def _is_sdk_mode_installed(self, mode):
        try:
            import android_setup
            return android_setup.is_image_mode_installed(self.sdk, mode)
        except Exception:
            return False

    def get_state(self):
        self.ui_ready_event.set()
        with self.lock:
            total_bytes = 0
            any_disk_ready = False
            machine_rows = []
            for m in self.machines:
                cached = self._disk_cache.get(m.index)
                if cached is not None:
                    used = cached[1]
                    total_bytes += used
                    any_disk_ready = True
                    used_label = f'{used / (1024 ** 3):.1f} GB'
                else:
                    used_label = '…'
                prof = self.core.PROFILES.get(m.profile, self.core.PROFILES['Mượt'])
                disp = m.display_settings(prof)
                ram_mb = self._ram_cache.get(m.index, 0) if m.running else 0
                ram_label = f'RAM {ram_mb / 1024:.1f} GB' if ram_mb > 0 else ''
                km_summary = self.keymapper.get_summary(m) if (m.running and not m.is_tv) else None
                drv_label, drv_free_gb = _drive_free_info(m.avd_home)
                has_userdata = (m.device_dir / 'userdata-qemu.img').is_file() or (m.device_dir / 'userdata-qemu.img.qcow2').is_file()
                actual_sto_gb = m.actual_storage_gb() if has_userdata else m.storage_gb
                machine_rows.append({
                    'index': m.index,
                    'name': m.name,
                    'model_id': m.model_id,
                    'model_label': m.model.label,
                    'category': m.category,
                    'is_tv': m.is_tv,
                    'api_level': m.api_level,
                    'api_label': m.api_label,
                    'android_version_label': m.android_version_label,
                    'resolution': f'{disp.width} × {disp.height}',
                    'profile': m.profile,
                    'graphics': m.graphics,
                    'storage_gb': m.storage_gb,
                    'actual_storage_gb': actual_sto_gb,
                    'drive_label': drv_label,
                    'drive_free_gb': round(drv_free_gb, 1),
                    'has_userdata': has_userdata,
                    'audio': m.audio,
                    'mic_enabled': bool(m.mic_enabled),
                    'camera_front': m.camera_front,
                    'camera_back': m.camera_back,
                    'clipboard_sync': bool(m.clipboard_sync),
                    'mcp_enabled': bool(getattr(m, 'mcp_enabled', False)),
                    'tags': list(m.tags),
                    'fullscreen': bool(m.fullscreen),
                    'root_mode': m.root_mode,
                    'auto_clean_ram': m.auto_clean_ram,
                    'eco_mode': m.eco_mode,
                    'shaking': bool(m.shaking),
                    'always_on_top': bool(m.always_on_top),
                    'proxy_mode': m.proxy_mode,
                    'proxy_address': m.proxy_address,
                    'running': False if getattr(m, 'headless_task', False) else m.running,
                    'booted': False if getattr(m, 'headless_task', False) else m.booted,
                    'busy': m.busy,
                    'ram_mb': ram_mb,
                    'ram_label': ram_label,
                    'keymap': km_summary,
                    'status_title': m.status[0],
                    'status_detail': m.status[1],
                    'disk_used_label': used_label,
                    'compact_msg': self._compact_msg.get(m.index, ''),
                    'action_msg': self._action_msg.get(m.index, ''),
                })
            c_dir = self.core.default_new_avds_dir()
            c_drv, c_free_gb = _drive_free_info(c_dir)
            return {
                'version': self.core.APP_VERSION,
                'keymap_supported': self.core.IS_WINDOWS,
                'ontop_supported': self.core.IS_WINDOWS,
                'sdk_path': str(self.sdk),
                'sdk_installed': self._is_sdk_installed(),
                'sdk_installed_36': self._is_sdk_mode_installed('playstore_36'),
                'recommended_profile': self.core.recommended_profile(),
                'default_graphics': 'Tự động' if self.core.IS_MACOS else 'GPU của máy',
                'default_create_dir': str(c_dir),
                'create_drive_label': c_drv,
                'create_drive_free_gb': round(c_free_gb, 1),
                'next_index': self.next_index,
                'total_disk_label': f'{total_bytes / (1024 ** 3):.1f} GB' if any_disk_ready else 'Đang tính…',
                'machines': machine_rows,
                'multi_sync': self.multi_sync.status(),
                'macro': self.macros.status(),
                'mcp': self.mcp_http.status(),
                'notice': self.notice,
                'sdk_setup': {
                    'active': self.sdk_setup_active,
                    'title': self.sdk_setup_title,
                    'detail': self.sdk_setup_detail,
                    'percent': self.sdk_setup_percent,
                },
                'pending_update_prompt': self.pending_update_prompt,
            }

    def ack_update_prompt(self, version):
        with self.lock:
            self.update_prompted_version = version
            self.pending_update_prompt = None
        return {'ok': True}

    def start_machine(self, index, cold_boot=False):
        with self.lock:
            m = self._find_machine(int(index))
            if not m or m.busy or self.closing:
                return {'ok': False}
            if not m.installed:
                mode = m.image_mode
                threading.Thread(target=self._start_sdk_setup, args=(False, mode), daemon=True).start()
                return {'ok': False, 'needs_sdk': True}
            if m.running and not cold_boot:
                return {'ok': False}
            profile = self.core.PROFILES[m.profile]
            # P0: Host RAM & Windows Commit Charge guard before launching a new VM
            if not m.running:
                mem_st = self.core.host_memory_status()
                need_mb = m.allocated_memory(profile) + 350
                avail_commit = mem_st.get('avail_commit_mb', 0)
                avail_phys = mem_st.get('avail_phys_mb', 0)
                if avail_commit > 0 and avail_phys > 0 and avail_phys < 1536 and avail_commit < need_mb:
                    msg = (
                        f'RAM trống ({avail_phys / 1024:.1f} GB) và bộ nhớ Commit Windows ({avail_commit / 1024:.1f} GB) đang ở mức cạn, '
                        f'không đủ để mở "{m.name}" (cần ~{need_mb / 1024:.1f} GB). Hãy đóng bớt ứng dụng/máy ảo hoặc chuyển sang Siêu nhẹ.'
                    )
                    m.status = ('Không đủ RAM trống', msg)
                    self._set_notice(f'Cảnh báo RAM — {m.name}', msg)
                    return {'ok': False, 'error': msg}
                if (avail_phys > 0 and avail_phys < need_mb + 512) or (avail_commit > 0 and avail_commit < need_mb):
                    self._set_notice(
                        f'⚠ RAM / Commit Windows thấp (trống {avail_phys / 1024:.1f} GB RAM · {avail_commit / 1024:.1f} GB Commit)',
                        f'Đang mở "{m.name}" (~{need_mb / 1024:.1f} GB). Windows có thể chậm nếu mở thêm máy — nên dùng Siêu nhẹ hoặc Treo nhiều máy.',
                    )
            previous_radio = m.radio
            previous_build_key = m.build_key
            if previous_radio is None or previous_radio.imei is None or previous_build_key is None:
                try:
                    profiles = [entry.radio for entry in self.machines]
                    m.radio = (
                        previous_radio.with_imei(profiles)
                        if previous_radio
                        else self.core.RadioProfile.create(m.index, profiles)
                    )
                    if previous_build_key is None:
                        m.build_key = secrets.token_hex(8)
                    self._save_machines()
                except (OSError, ValueError) as error:
                    m.radio = previous_radio
                    m.build_key = previous_build_key
                    m.status = ('Chưa lưu được thông tin máy', str(error))
                    self._set_notice(f'Lỗi lưu cấu hình {m.name}', str(error))
                    return {'ok': False}
            m.busy = True
            m.status = ('Đang khởi động lại…' if cold_boot else 'Đang khởi động…', 'Vui lòng chờ Android khởi tạo.')
            renderer = m.renderer
            audio = m.audio
            was_running = m.running

        def worker():
            try:
                if was_running and cold_boot:
                    m.stop()
                    deadline = time.monotonic() + 15
                    while m.running and time.monotonic() < deadline:
                        time.sleep(0.25)
                m.reap()
                m.start(profile, renderer, audio, cold_boot=bool(cold_boot))
                m.status = ('Đang mở Android…', 'Cửa sổ máy ảo sẽ hiện trong giây lát.')
                self.analytics.track('machine_start', profile=m.profile, graphics=renderer, root=m.root_mode)
            except Exception as error:
                m.reap()
                m.status = ('Chưa khởi động được', str(error))
                if self.core.IS_WINDOWS and isinstance(error, self.core.VirtualizationError):
                    if error.kind == 'whpx_missing':
                        self._set_notice(
                            'Windows chưa bật ảo hóa (WHPX)',
                            str(error),
                            action_label='⚡ Bật ảo hóa tự động',
                            action_id='fix_whpx',
                        )
                    else:
                        self._set_notice(
                            'BIOS chưa bật ảo hóa CPU (VT-x / SVM)',
                            str(error),
                            action_label='📖 Xem hướng dẫn',
                            action_id='open_whpx_guide',
                        )
                else:
                    self._set_notice(f'Lỗi khởi động {m.name}', str(error))
            finally:
                m.busy = False

        self.work.submit(worker)
        return {'ok': True}

    def stop_machine(self, index):
        with self.lock:
            m = self._find_machine(int(index))
            if not m or m.busy or not m.running:
                return {'ok': False}
            m.busy = True
            m.status = ('Đang dừng…', 'Đang lưu trạng thái máy ảo.')

        def worker():
            try:
                self.keymapper.stop_machine(m.index)
                m.stop()
                m.reap()
                with self.lock:
                    self._ram_cache.pop(m.index, None)
                    self._action_msg.pop(m.index, None)
                m.status = ('Đã dừng', 'Bấm ▶ để khởi động lại.')
            except Exception as error:
                m.status = ('Chưa dừng được', str(error))
                self._set_notice(f'Lỗi dừng {m.name}', str(error))
            finally:
                m.busy = False

        self.work.submit(worker)
        return {'ok': True}

    def update_machine(self, index, changes):
        with self.lock:
            m = self._find_machine(int(index))
            if not m or m.busy:
                return {'ok': False}
            if 'auto_clean_ram' in changes:
                m.auto_clean_ram = bool(changes['auto_clean_ram'])
                if m.auto_clean_ram and m.running and m.last_ram_clean == 0.0:
                    m.last_ram_clean = time.monotonic()
            if 'clipboard_sync' in changes:
                m.clipboard_sync = bool(changes['clipboard_sync'])
            if 'tags_csv' in changes:
                m.tags = [x.strip()[:24] for x in str(changes['tags_csv'] or '').split(',') if x.strip()][:8]
            if 'tags' in changes and isinstance(changes['tags'], list):
                m.tags = [str(x).strip()[:24] for x in changes['tags'] if str(x).strip()][:8]
            hw_media_changed = False
            if 'mic_enabled' in changes:
                m.mic_enabled = bool(changes['mic_enabled'])
                hw_media_changed = True
            if 'camera_front' in changes:
                val = str(changes['camera_front'] or 'none').strip() or 'none'
                if val == 'virtualscene':
                    val = 'emulated'
                m.camera_front = val
                # Windows DirectShow cannot open the same physical webcamN on both front & back simultaneously
                if val.startswith('webcam') and m.camera_back == val:
                    m.camera_back = 'none'
                hw_media_changed = True
            if 'camera_back' in changes:
                val = str(changes['camera_back'] or 'none').strip() or 'none'
                m.camera_back = val
                if val.startswith('webcam') and m.camera_front == val:
                    m.camera_front = 'none'
                hw_media_changed = True
            if hw_media_changed and m.running:
                self._action_msg[m.index] = 'Đã lưu Camera/Micro — Bấm "↻ Khởi động lại" để máy ảo nhận thiết bị mới.'
            if not m.running:
                if 'profile' in changes and changes['profile'] in self.core.PROFILES:
                    m.profile = changes['profile']
                if 'graphics' in changes and changes['graphics'] in self.core.GRAPHICS:
                    m.graphics = changes['graphics']
                    m.gpu_fallback_tried = False
                if 'storage_gb' in changes:
                    try:
                        val = int(changes['storage_gb'])
                        if val in self.core.STORAGE_OPTIONS:
                            m.storage_gb = val
                    except (TypeError, ValueError):
                        pass
                if 'audio' in changes:
                    m.audio = bool(changes['audio'])
                if 'root_mode' in changes:
                    want_root = bool(changes['root_mode'])
                    if want_root and (m.is_tv or m.api_level != self.core.DEFAULT_API_LEVEL):
                        return {'ok': False, 'error': 'Root hiện chỉ hỗ trợ Android 14.'}
                    if not m.is_tv and m.api_level == self.core.DEFAULT_API_LEVEL:
                        m.root_mode = want_root
                        if m.root_mode and not m.installed:
                            threading.Thread(target=self._start_sdk_setup, args=(False, 'root'), daemon=True).start()
                if 'proxy_mode' in changes and changes['proxy_mode'] in self.core.PROXY_MODE_LABELS:
                    m.proxy_mode = changes['proxy_mode']
                if 'proxy_address' in changes:
                    m.proxy_address = str(changes['proxy_address']).strip()
            self._save_machines()
        return {'ok': True}

    def clean_ram(self, index):
        with self.lock:
            m = self._find_machine(int(index))
            if not m or not m.running or not m.booted or m.busy:
                return {'ok': False, 'message': 'Máy ảo chưa sẵn sàng để dọn RAM.'}
            self._action_msg[m.index] = 'Đang xả cache & dọn RAM nền…'

        def worker():
            try:
                ok, msg = m.clean_ram()
                ram_mb = m.memory_usage_mb()
                with self.lock:
                    if ram_mb > 0:
                        self._ram_cache[m.index] = ram_mb
                    self._action_msg[m.index] = msg
                if ok:
                    m.status = ('Đã dọn RAM', msg)
            except Exception as error:
                with self.lock:
                    self._action_msg[m.index] = f'Lỗi dọn RAM: {error}'

        self.work.submit(worker)
        return {'ok': True}

    def toggle_eco(self, index):
        with self.lock:
            m = self._find_machine(int(index))
            if not m or not m.running or not m.booted or m.busy:
                return {'ok': False, 'message': 'Máy ảo chưa sẵn sàng.'}
            target = not m.eco_mode
            self._action_msg[m.index] = 'Đang bật Treo game (Eco)…' if target else 'Đang tắt Treo game (Eco)…'

        def worker():
            try:
                ok, msg = m.set_eco_mode(target)
                ram_mb = m.memory_usage_mb()
                with self.lock:
                    if ram_mb > 0:
                        self._ram_cache[m.index] = ram_mb
                    self._action_msg[m.index] = msg
                if ok:
                    m.status = ('Treo game (Eco) đang bật' if m.eco_mode else 'Android sẵn sàng', msg)
            except Exception as error:
                with self.lock:
                    self._action_msg[m.index] = f'Lỗi Eco: {error}'

        self.work.submit(worker)
        return {'ok': True}

    def open_keymap_editor(self, index):
        with self.lock:
            m = self._find_machine(int(index))
            if not m or not m.running:
                return {'ok': False, 'message': 'Hãy khởi động máy ảo trước khi mở cài phím.'}
        ok, msg = self.keymapper.toggle_editor(m)
        with self.lock:
            self._action_msg[m.index] = msg
        return {'ok': ok, 'message': msg}

    def toggle_keymap(self, index):
        with self.lock:
            m = self._find_machine(int(index))
            if not m or not m.running or m.is_tv:
                return {'ok': False}
        sess = self.keymapper.ensure_session(m)
        enabled = sess.toggle_enabled()
        with self.lock:
            self._action_msg[m.index] = 'Đã bật phím chơi game (F1 để tạm dừng khi chat).' if enabled else 'Đã tạm dừng phím chơi game.'
        return {'ok': True, 'enabled': enabled}

    def _set_action_msg(self, index, text):
        with self.lock:
            self._action_msg[int(index)] = str(text or '')

    def quick_control(self, index, action):
        with self.lock:
            m = self._find_machine(int(index))
            if not m:
                return {'ok': False, 'message': 'Không tìm thấy máy ảo.'}
            act = str(action or '').strip()
            if act == 'ontop':
                if not m.running or m.busy:
                    return {'ok': False, 'message': 'Hãy khởi động máy ảo trước khi ghim trên cùng.'}
            elif not m.running or not m.booted or m.busy:
                return {'ok': False, 'message': 'Chờ máy ảo khởi động xong để điều khiển.'}
            if act == 'rotate' and m.is_tv:
                return {'ok': False, 'message': 'Android TV không hỗ trợ xoay màn hình.'}
            if act == 'recents' and m.is_tv:
                return {'ok': False, 'message': 'Android TV không dùng nút Đa nhiệm.'}
            if act == 'shake' and m.is_tv:
                return {'ok': False, 'message': 'Android TV không hỗ trợ cảm biến lắc.'}
            if act not in ('rotate', 'screenshot', 'shake', 'ontop', 'fullscreen') and act not in self.core.QUICK_CONTROL_KEYS:
                return {'ok': False, 'message': 'Thao tác điều khiển không hợp lệ.'}

        if act == 'fullscreen':
            try:
                if self.core.IS_WINDOWS:
                    self.keymapper.ensure_session(m)
                _fs, msg = m.toggle_fullscreen()
                with self.lock:
                    self._action_msg[m.index] = msg
                return {'ok': True, 'message': msg}
            except Exception as error:
                with self.lock:
                    self._action_msg[m.index] = f'Lỗi toàn màn hình: {error}'
                return {'ok': False, 'message': str(error)}

        if act == 'ontop':
            try:
                _pinned, msg = m.toggle_always_on_top()
                with self.lock:
                    self._action_msg[m.index] = msg
                return {'ok': True, 'message': msg}
            except Exception as error:
                with self.lock:
                    self._action_msg[m.index] = f'Lỗi ghim trên cùng: {error}'
                return {'ok': False, 'message': str(error)}

        if act == 'screenshot':
            with self.lock:
                self._action_msg[m.index] = 'Đang chụp màn hình…'

            def shot_worker():
                try:
                    out_path = m.capture_screenshot()
                    msg = f'Đã lưu ảnh chụp: {out_path.name} (Pictures/VietDroid)'
                    with self.lock:
                        self._action_msg[m.index] = msg
                except Exception as error:
                    with self.lock:
                        self._action_msg[m.index] = f'Chụp màn hình lỗi: {error}'

            self.work.submit(shot_worker)
            return {'ok': True, 'message': 'Đang chụp màn hình…'}

        def key_worker():
            try:
                if act == 'rotate':
                    m.rotate_display()
                    with self.lock:
                        self._action_msg[m.index] = 'Đã xoay màn hình 90° (ứng dụng khóa dọc sẽ giữ nguyên hướng).'
                elif act == 'shake':
                    _active, msg = m.toggle_shaking()
                    with self.lock:
                        self._action_msg[m.index] = msg
                    if self.multi_sync.active and self.multi_sync.master_id == m.index:
                        for sid in list(self.multi_sync.slave_ids):
                            sm = self._find_machine(sid)
                            if sm and sm.running and sm.booted and not sm.is_tv:
                                with contextlib.suppress(Exception):
                                    sm.set_shaking(_active) if hasattr(sm, 'set_shaking') else (sm.start_shaking() if _active else sm.stop_shaking())
                else:
                    m.send_quick_key(act)
                    if self.multi_sync.active and self.multi_sync.master_id == m.index:
                        kc = self.core.QUICK_CONTROL_KEYS.get(act)
                        if kc is not None:
                            self.multi_sync.broadcast_keyevent(kc)
            except Exception as error:
                with self.lock:
                    self._action_msg[m.index] = f'Lỗi điều khiển: {error}'

        self.work.submit(key_worker)
        return {'ok': True}

    def open_screenshots(self):
        folder = self.core.SCREENSHOTS_DIR
        with contextlib.suppress(OSError):
            folder.mkdir(parents=True, exist_ok=True)
        self._open_file(folder)
        return {'ok': True}

    def rename_machine(self, index, new_name):
        with self.lock:
            m = self._find_machine(int(index))
            if not m or m.busy:
                return {'ok': False}
            cleaned = self.core.machine_name(new_name)
            if not cleaned:
                return {'ok': False}
            old_name = m.name
            m.name = cleaned
            self._save_machines()
            if m.running:
                win = m.window_handle()
                if win:
                    m.update_window_title(win)
            self._set_notice('Đã đổi tên', f'Đã đổi tên máy “{old_name}” thành “{cleaned}”.')
        return {'ok': True}

    def create_machine(self, payload):
        with self.lock:
            model_id = payload.get('model_id')
            if model_id not in self.core.DEVICE_MODELS:
                return {'ok': False, 'error': 'Dòng máy không hợp lệ.'}
            index = self.next_index
            name = self.core.machine_name(payload.get('name')) or f'Máy {index}'
            avd_home = self.core.storage_home(payload.get('avd_home'))
            if self.core.IS_WINDOWS and avd_home.parent == avd_home:
                avd_home = avd_home / 'VietDroid-AVD'
            path_issue = _unsafe_emu_path_reason(avd_home)
            if path_issue:
                return {'ok': False, 'error': path_issue}
            if avd_home != self.core.AVDS:
                with contextlib.suppress(OSError):
                    avd_home.mkdir(parents=True, exist_ok=True)
            profile = payload.get('profile') if payload.get('profile') in self.core.PROFILES else self.core.recommended_profile()
            default_gfx = 'Tự động' if self.core.IS_MACOS else 'GPU của máy'
            graphics = payload.get('graphics') if payload.get('graphics') in self.core.GRAPHICS else default_gfx
            try:
                storage_gb = int(payload.get('storage_gb', self.core.DEFAULT_STORAGE_GB))
            except (TypeError, ValueError):
                storage_gb = self.core.DEFAULT_STORAGE_GB
            if storage_gb not in self.core.STORAGE_OPTIONS:
                storage_gb = self.core.DEFAULT_STORAGE_GB
            drv_label, drv_free_gb = _drive_free_info(avd_home)
            need_gb = storage_gb * 1.22
            if drv_free_gb > 0 and drv_free_gb < need_gb:
                max_safe = max((gb for gb in self.core.STORAGE_OPTIONS if gb * 1.22 <= drv_free_gb), default=8)
                return {
                    'ok': False,
                    'error': (
                        f'Ổ {drv_label} hiện chỉ còn {drv_free_gb:.1f} GB trống, không đủ cho mức bộ nhớ trong {storage_gb} GB bạn đang chọn '
                        f'(giới hạn ổ cứng máy tính, không phải lỗi VietDroid). '
                        f'Hãy chọn {max_safe} GB (thực tế 8–16 GB đã dư dùng) hoặc chọn ổ đĩa khác.'
                    ),
                }
            model = self.core.DEVICE_MODELS[model_id]
            is_tv = model.category in ('android_tv', 'google_tv')
            try:
                api_level = self.core.normalize_api_level(payload.get('api_level', self.core.DEFAULT_API_LEVEL), strict=True)
            except ValueError as exc:
                return {'ok': False, 'error': str(exc)}
            if is_tv:
                api_level = self.core.DEFAULT_API_LEVEL
            if bool(payload.get('root_mode')) and api_level != self.core.DEFAULT_API_LEVEL:
                return {'ok': False, 'error': 'Root hiện chỉ hỗ trợ Android 14 (chưa hỗ trợ Android 16).'}
            root_mode = bool(payload.get('root_mode')) and not is_tv and api_level == self.core.DEFAULT_API_LEVEL
            proxy_mode = payload.get('proxy_mode', 'none')
            if proxy_mode not in self.core.PROXY_MODE_LABELS:
                proxy_mode = 'none'
            settings = {
                'index': index,
                'name': name,
                'model': model_id,
                'api_level': api_level,
                'report_model': True,
                'fingerprint_product': 'android_x86_64',
                'guest_serial': 'VD' + secrets.token_hex(8).upper(),
                'build_key': secrets.token_hex(8),
                'profile': profile,
                'graphics': graphics,
                'storage_gb': storage_gb,
                'audio': bool(payload.get('audio', True)),
                'root_mode': root_mode,
                'proxy_mode': proxy_mode,
                'proxy_address': str(payload.get('proxy_address', '')).strip(),
            }
            if avd_home != self.core.AVDS:
                settings['avd_home'] = str(avd_home)
            machine = self.core.Android(self.sdk, index, settings)
            try:
                with machine.reserve_storage():
                    self.machines.append(machine)
                    self.next_index = index + 1
                    self._save_machines()
            except Exception as error:
                if machine in self.machines:
                    self.machines.remove(machine)
                return {'ok': False, 'error': str(error)}

            if not machine.installed:
                threading.Thread(target=self._start_sdk_setup, args=(False, machine.image_mode), daemon=True).start()
            else:
                self._set_notice('Đã tạo máy mới', f'Đã tạo máy “{machine.name}” ({model.label} · {machine.api_label} · {storage_gb} GB). Bấm ▶ để khởi động.')
            return {'ok': True, 'index': index}

    def delete_machine(self, index):
        with self.lock:
            m = self._find_machine(int(index))
            if not m or m.running or m.busy:
                return {'ok': False}
            self.machines.remove(m)
            pending = self.core.PendingDeletion(m.name, m.avd_home, m.build_key, m.api_level)
            self.deleting[m.index] = pending
            self._save_machines()

        def worker():
            try:
                self.core.purge_machine(m.index, pending)
                with self.lock:
                    self.deleting.pop(m.index, None)
                    self._save_machines()
                self._set_notice('Đã xóa máy', f'Đã xóa vĩnh viễn máy “{m.name}” và giải phóng ổ cứng.')
            except Exception as error:
                self._set_notice('Chưa xóa xong dữ liệu máy', str(error))

        self.work.submit(worker)
        return {'ok': True}

    def compact_machine(self, index):
        with self.lock:
            m = self._find_machine(int(index))
            if not m or m.busy:
                return {'ok': False, 'message': 'Máy đang bận xử lý tác vụ khác.'}
            m.busy = True
            m.status = ('Đang thu gọn dung lượng…', 'Giữ nguyên toàn bộ ứng dụng, tài khoản & thông số máy.')
            self._compact_msg[m.index] = 'Đang nén đĩa ảo (giữ nguyên dữ liệu)…'

        def worker():
            try:
                ok, msg = m.compact_disk()
                used = m.disk_usage_bytes()
                with self.lock:
                    self._disk_cache[m.index] = (time.monotonic(), used)
                    self._compact_msg[m.index] = msg
                m.status = ('Đã thu gọn dung lượng' if ok else 'Thu gọn thất bại', msg)
                if not ok:
                    self._set_notice(f'Thu gọn {m.name}', msg)
            except Exception as error:
                with self.lock:
                    self._compact_msg[m.index] = f'Lỗi: {error}'
                m.status = ('Thu gọn thất bại', str(error))
            finally:
                m.busy = False

        self.work.submit(worker)
        return {'ok': True, 'message': 'Đang thu gọn đĩa ảo…'}

    def list_machine_apps(self, index):
        with self.lock:
            m = self._find_machine(int(index))
            if not m:
                return {'ok': False, 'message': 'Không tìm thấy máy ảo.', 'apps': [], 'cached': False}
            is_live = bool(m.running and m.booted)
        if not is_live:
            return {'ok': True, 'cached': True, 'apps': m.load_cached_apps()}
        try:
            apps = m.list_installed_apps_detailed()
            return {'ok': True, 'cached': False, 'apps': apps}
        except Exception as error:
            cached = m.load_cached_apps()
            if cached:
                return {'ok': True, 'cached': True, 'apps': cached}
            return {'ok': False, 'message': str(error), 'apps': [], 'cached': False}

    def uninstall_machine_apps(self, index, packages, compact_after=True):
        with self.lock:
            m = self._find_machine(int(index))
            if not m or m.busy:
                return {'ok': False, 'message': 'Máy đang bận xử lý tác vụ khác.'}
            is_live = bool(m.running and m.booted)
            pkgs = [str(p or '').strip() for p in (packages or []) if str(p or '').strip()]
            if not pkgs:
                return {'ok': False, 'message': 'Chưa chọn ứng dụng nào.'}
            m.busy = True
            do_compact = True if not is_live else bool(compact_after)
            m.status = ('Đang xóa ứng dụng…', f'Đang xóa {len(pkgs)} ứng dụng…')
            self._compact_msg[m.index] = 'Đang xóa ứng dụng…'

        def worker():
            try:
                if not is_live:
                    ok, msg, _removed = m.uninstall_apps_offline_and_reclaim(pkgs)
                else:
                    ok, msg, _removed = m.uninstall_apps_and_reclaim(pkgs, compact_after=do_compact)
                used = m.disk_usage_bytes()
                with self.lock:
                    self._disk_cache[m.index] = (time.monotonic(), used)
                    self._compact_msg[m.index] = msg
                m.status = ('Đã xóa ứng dụng' if ok else 'Xóa ứng dụng thất bại', msg)
                if not ok:
                    self._set_notice(f'Xóa ứng dụng {m.name}', msg)
            except Exception as error:
                with self.lock:
                    self._compact_msg[m.index] = f'Lỗi: {error}'
                m.status = ('Xóa ứng dụng thất bại', str(error))
            finally:
                m.busy = False

        if do_compact or not is_live:
            self.work.submit(worker)
            return {'ok': True, 'pending': True, 'message': 'Đang xóa ứng dụng…'}
        # Fast non-compact mode runs synchronously so the inline list refreshes immediately
        worker()
        with self.lock:
            final_msg = self._compact_msg.get(m.index, 'Đã gỡ xong.')
        return {'ok': True, 'message': final_msg}

    def export_machine(self, index):
        with self.lock:
            m = self._find_machine(int(index))
            if not m or m.running or m.busy or not self.window or self.sdk_setup_active:
                return {'ok': False}
            safe_name = ''.join(ch if ch.isalnum() or ch in ('-', '_') else '_' for ch in m.name).strip('_') or f'May_{m.index}'
            dlg_save = webview.FileDialog.SAVE if hasattr(webview, 'FileDialog') else webview.SAVE_DIALOG
        chosen = self.window.create_file_dialog(
            dlg_save,
            save_filename=f'VietDroid-{safe_name}.vdbak',
            file_types=('Sao lưu VietDroid (*.vdbak)', 'Tất cả tệp (*.*)'),
        )
        if not chosen:
            return {'ok': False}
        dest_path = Path(chosen[0] if isinstance(chosen, (list, tuple)) else chosen)

        with self.lock:
            m.busy = True
            self.sdk_setup_active = True
            self.sdk_setup_title = f'Đang sao lưu “{m.name}”…'
            self.sdk_setup_detail = 'Đang nén dữ liệu máy ảo (giữ nguyên app, tài khoản & IMEI)…'
            self.sdk_setup_percent = 2.0

        def on_prog(title, detail, frac):
            with self.lock:
                self.sdk_setup_title = title
                self.sdk_setup_detail = detail
                self.sdk_setup_percent = max(2.0, min(99.0, float(frac) * 100.0))

        def worker():
            try:
                out_file, out_bytes = m.export_backup(dest_path, progress_callback=on_prog)
                size_gb = out_bytes / (1024 ** 3)
                size_str = f'{size_gb:.2f} GB' if size_gb >= 0.5 else f'{out_bytes / (1024 ** 2):.1f} MB'
                m.status = ('Đã sao lưu xong', out_file.name)
                self._set_notice(
                    'Sao lưu máy ảo thành công',
                    f'Đã xuất “{m.name}” ra {out_file} ({size_str}). Khi cài lại Windows hoặc sang máy mới, bấm 📥 Nhập máy để khôi phục nguyên vẹn!',
                )
            except Exception as error:
                m.status = ('Sao lưu lỗi', str(error))
                self._set_notice('Sao lưu thất bại', str(error))
            finally:
                with self.lock:
                    m.busy = False
                    self.sdk_setup_active = False

        self.work.submit(worker)
        return {'ok': True}

    def import_machine(self):
        if not self.window or self.sdk_setup_active:
            return {'ok': False}
        dlg_open = webview.FileDialog.OPEN if hasattr(webview, 'FileDialog') else webview.OPEN_DIALOG
        files = self.window.create_file_dialog(
            dlg_open,
            file_types=('Sao lưu VietDroid (*.vdbak)', 'Tất cả tệp (*.*)'),
        )
        if not files:
            return {'ok': False}
        backup_path = Path(files[0])

        with self.lock:
            self.sdk_setup_active = True
            self.sdk_setup_title = 'Đang kiểm tra tệp sao lưu…'
            self.sdk_setup_detail = backup_path.name
            self.sdk_setup_percent = 2.0

        def on_prog(title, detail, frac):
            with self.lock:
                self.sdk_setup_title = title
                self.sdk_setup_detail = detail
                self.sdk_setup_percent = max(2.0, min(99.0, float(frac) * 100.0))

        def worker():
            machine = None
            try:
                manifest = self.core.read_backup_manifest(backup_path)
                src = dict(manifest['settings'])
                with self.lock:
                    index = self.next_index
                    existing_names = {entry.name for entry in self.machines}
                    base_name = self.core.machine_name(src.get('name')) or f'Máy {index}'
                    name = base_name if base_name not in existing_names else f'{base_name} (Khôi phục)'[:self.core.MAX_MACHINE_NAME]
                    avd_home = self.core.default_new_avds_dir()
                    # Check free space before extracting multi-GB backup archive
                    try:
                        import zipfile as _zf
                        with _zf.ZipFile(backup_path, 'r') as zchk:
                            uncompressed = sum(mi.file_size for mi in zchk.infolist() if mi.filename.startswith('avd/'))
                        drv_lbl, free_gb = _drive_free_info(avd_home)
                        need_gb = (uncompressed * 1.10) / (1024 ** 3)
                        if free_gb > 0 and need_gb > 0 and free_gb < need_gb:
                            raise RuntimeError(
                                f'Ổ {drv_lbl} hiện chỉ còn {free_gb:.1f} GB trống, không đủ để khôi phục tệp sao lưu này '
                                f'(cần tối thiểu ~{need_gb:.1f} GB trống). Hãy giải phóng ổ đĩa rồi thử lại.'
                            )
                    except RuntimeError:
                        raise
                    except Exception:
                        pass
                    src['index'] = index
                    src['name'] = name
                    if not src.get('build_key'):
                        src['build_key'] = secrets.token_hex(8)
                    if avd_home != self.core.AVDS:
                        src['avd_home'] = str(avd_home)
                    else:
                        src.pop('avd_home', None)
                    # Avoid console_port collision if restoring on the same PC alongside the original VM
                    used_ports = {e.radio.console_port for e in self.machines if e.radio is not None}
                    radio_dict = src.get('radio')
                    if isinstance(radio_dict, dict) and radio_dict.get('console_port') in used_ports:
                        port = 5554 + 2 * (index - 1) if index <= 16 else 20000 + 2 * (index - 17)
                        while port in used_ports and port <= 65532:
                            port += 2
                        radio_dict = dict(radio_dict, console_port=port)
                        src['radio'] = radio_dict
                    machine = self.core.Android(self.sdk, index, src)
                    machine.busy = True
                    with machine.reserve_storage():
                        self.machines.append(machine)
                        self.next_index = index + 1
                        self._save_machines()

                self.core.extract_backup_avd(backup_path, machine.device_dir, machine.name, progress_callback=on_prog)
                prof = self.core.PROFILES.get(machine.profile, self.core.PROFILES['Mượt'])
                machine.configure(prof, machine.renderer)
                used = machine.disk_usage_bytes()
                with self.lock:
                    self._disk_cache[machine.index] = (time.monotonic(), used)
                if not machine.installed:
                    machine.status = (f'Cần tải gói {machine.android_version_label}', f'Bấm ▶ để tải {machine.android_version_label} rồi khởi động.')
                    self._set_notice(
                        'Khôi phục máy ảo thành công',
                        f'Đã nhập máy “{machine.name}” ({machine.api_label}) từ {backup_path.name}. Máy này cần gói {machine.android_version_label} — bấm ▶ để tự tải và khởi động!',
                    )
                else:
                    machine.status = ('Đã khôi phục xong', 'Bấm ▶ để khởi động với đầy đủ app & tài khoản.')
                    self._set_notice(
                        'Khôi phục máy ảo thành công',
                        f'Đã nhập máy “{machine.name}” ({machine.api_label}) từ {backup_path.name}. Bấm ▶ để khởi động ngay!',
                    )
            except Exception as error:
                if machine is not None:
                    with self.lock:
                        if machine in self.machines:
                            self.machines.remove(machine)
                            self._save_machines()
                    with contextlib.suppress(Exception):
                        if machine.device_dir.is_dir():
                            shutil.rmtree(machine.device_dir, ignore_errors=True)
                        ini_p = machine.avd_home / f'{machine.device}.ini'
                        ini_p.unlink(missing_ok=True)
                self._set_notice('Khôi phục thất bại', str(error))
            finally:
                with self.lock:
                    if machine is not None:
                        machine.busy = False
                    self.sdk_setup_active = False

        self.work.submit(worker)
        return {'ok': True}

    def open_store(self, index):
        m = self._find_machine(int(index))
        if not m or not m.running or not m.booted:
            return {'ok': False}

        def worker():
            try:
                m.open_store()
            except Exception as error:
                m.status = ('Chưa mở được CH Play', str(error))
                self._set_notice('Mở CH Play thất bại', str(error))

        self.work.submit(worker)
        return {'ok': True}

    def install_apk(self, index):
        m = self._find_machine(int(index))
        if not m or not m.running or not self.window:
            return {'ok': False}
        dlg_open = webview.FileDialog.OPEN if hasattr(webview, 'FileDialog') else webview.OPEN_DIALOG
        files = self.window.create_file_dialog(
            dlg_open,
            file_types=('Ứng dụng Android (*.apk;*.xapk;*.apkm;*.apks)', 'Tất cả tệp (*.*)'),
        )
        if not files:
            return {'ok': False}
        apk_path = Path(files[0])

        def worker():
            m.busy = True
            m.status = ('Đang cài APK…', apk_path.name)
            try:
                m.install(apk_path)
                m.status = ('Đã cài xong APK', apk_path.name)
                self._set_notice('Cài APK thành công', f'Đã cài {apk_path.name} vào máy “{m.name}”.')
            except Exception as error:
                m.status = ('Cài APK lỗi', str(error))
                self._set_notice('Cài APK thất bại', str(error))
            finally:
                m.busy = False

        self.work.submit(worker)
        return {'ok': True}

    def create_shortcut(self, index):
        m = self._find_machine(int(index))
        if not m:
            return {'ok': False}
        try:
            self.core.update_machine_shortcuts(m.index, m.name, create=True)
            self._set_notice('Đã tạo lối tắt', f'Đã thêm lối tắt “VietDroid - {m.name}” ra Desktop.')
            return {'ok': True}
        except Exception as error:
            self._set_notice('Chưa tạo được lối tắt', str(error))
            return {'ok': False}

    def test_proxy(self, index):
        m = self._find_machine(int(index))
        if not m:
            return {'ok': False, 'message': 'Không tìm thấy máy.'}
        if m.proxy_mode == 'none':
            return {'ok': False, 'message': 'Hãy chọn HTTP hoặc SOCKS5 trước.'}
        try:
            spec = self.core.parse_proxy(m.proxy_address, default_scheme=m.proxy_mode)
            if spec is None:
                return {'ok': False, 'message': 'Nhập host:port[:user:pass]'}
            info = self.core.test_proxy(spec, 12)
            loc_parts = [p for p in (info.get('country'), info.get('timezone')) if p]
            loc = f' ({" · ".join(loc_parts)})' if loc_parts else ''
            return {'ok': True, 'message': f'● OK · {info["ip"]}{loc} · {info["latency_ms"]} ms'}
        except Exception as error:
            return {'ok': False, 'message': f'Lỗi: {error}'}

    def pick_sdk(self):
        if not self.window:
            return {'ok': False}
        dlg_folder = webview.FileDialog.FOLDER if hasattr(webview, 'FileDialog') else webview.FOLDER_DIALOG
        folders = self.window.create_file_dialog(dlg_folder, directory=str(self.sdk))
        if not folders:
            return {'ok': False}
        chosen = Path(folders[0])
        warn = _unsafe_emu_path_reason(chosen)
        with self.lock:
            self.sdk = chosen
            self.core.write_text(self.core.SDK_PATH, str(chosen))
            for m in self.machines:
                m.set_sdk(chosen)
            if warn:
                self._set_notice('Cảnh báo đường dẫn SDK', f'{chosen}\n{warn}')
            else:
                self._set_notice('Đã đổi thư mục SDK', str(chosen))
        return {'ok': True}

    def pick_create_location(self):
        if not self.window:
            return ''
        dlg_folder = webview.FileDialog.FOLDER if hasattr(webview, 'FileDialog') else webview.FOLDER_DIALOG
        folders = self.window.create_file_dialog(
            dlg_folder,
            directory=str(self.core.default_new_avds_dir()),
        )
        if not folders:
            return ''
        chosen_path = Path(str(folders[0]))
        if self.core.IS_WINDOWS and chosen_path.parent == chosen_path:
            chosen_path = chosen_path / 'VietDroid-AVD'
        chosen = str(chosen_path)
        drv_lbl, free_gb = _drive_free_info(chosen)
        return {'path': chosen, 'drive_label': drv_lbl, 'drive_free_gb': round(free_gb, 1)}

    def open_log(self, index):
        m = self._find_machine(int(index)) if index else (self.machines[0] if self.machines else None)
        if not m:
            return {'ok': False}
        if not m.log.is_file():
            self._set_notice('Chưa có nhật ký', f'Máy “{m.name}” chưa có tệp nhật ký (hãy thử khởi động trước).')
            return {'ok': False}
        self._open_file(m.log)
        return {'ok': True}

    def open_guide(self):
        try:
            if webbrowser.open('https://vietdroid.com/va-loi/'):
                return {'ok': True}
        except Exception:
            pass
        readme = self.core.APP_DIR / 'README.md'
        if readme.is_file():
            self._open_file(readme)
        return {'ok': True}

    def open_website(self):
        with contextlib.suppress(Exception):
            webbrowser.open('https://vietdroid.com')
        return {'ok': True}

    def open_url(self, url):
        target = str(url or '').strip()
        if not target.startswith(('https://vietdroid.com', 'http://vietdroid.com', 'https://www.vietdroid.com', 'https://github.com/svfuns/Vietdroid', 'https://paypal.me/vietdroid')):
            return {'ok': False}
        if target.startswith('http://vietdroid.com'):
            target = 'https://' + target[len('http://'):]
        with contextlib.suppress(Exception):
            webbrowser.open(target)
        return {'ok': True}

    def _open_file(self, path):
        if self.core.IS_WINDOWS:
            with contextlib.suppress(OSError):
                os.startfile(str(path))
        elif self.core.IS_MACOS:
            with contextlib.suppress(OSError):
                subprocess.Popen(['open', str(path)])
        else:
            with contextlib.suppress(OSError):
                subprocess.Popen(['xdg-open', str(path)])

    def cancel_sdk_setup(self):
        self.sdk_setup_cancel.set()
        return {'ok': True}

    def _start_sdk_setup(self, automatic=False, mode='playstore'):
        with self.lock:
            if self.sdk_setup_active or self.closing:
                return
            self.sdk_setup_active = True
            self.sdk_setup_cancel.clear()
            labels = {
                'playstore': 'Đang tải Android 14 (CH Play chính chủ)…',
                'playstore_36': 'Đang tải Android 16 (CH Play chính chủ)…',
                'root': 'Đang tải ảnh Android 14 Root (Google APIs)…',
                'android_tv': 'Đang tải ảnh Android TV 14 chính chủ…',
                'google_tv': 'Đang tải ảnh Google TV 14 chính chủ…',
            }
            done_labels = {
                'playstore': 'Android 14',
                'playstore_36': 'Android 16',
                'root': 'Android 14 Root',
                'android_tv': 'Android TV 14',
                'google_tv': 'Google TV 14',
            }
            mode_label = done_labels.get(mode, 'Android 14')
            self.sdk_setup_title = labels.get(mode, f'Đang tải thành phần {mode_label}…')
            self.sdk_setup_detail = 'Đang kết nối máy chủ Google…'
            self.sdk_setup_percent = 1.0

        def on_progress(title, detail, fraction):
            with self.lock:
                self.sdk_setup_title = str(title)
                self.sdk_setup_detail = str(detail)
                self.sdk_setup_percent = max(0.0, min(100.0, float(fraction) * 100.0))

        try:
            import android_setup
            chosen_sdk = android_setup.install_android_sdk(
                self.sdk,
                cancel_event=self.sdk_setup_cancel,
                progress_callback=on_progress,
                root_mode=(mode == 'root'),
                image_mode=mode,
            )
            if chosen_sdk and chosen_sdk != self.sdk:
                with self.lock:
                    self.sdk = chosen_sdk
                    self.core.write_text(self.core.SDK_PATH, str(chosen_sdk))
                    for m in self.machines:
                        m.set_sdk(chosen_sdk)
            shown_whpx_prompt = False
            if self.core.IS_WINDOWS:
                with contextlib.suppress(Exception):
                    probe = self.core.Android(self.sdk)
                    acode, aout = probe.run([probe.emulator, '-accel-check'], 8)
                    if acode != 0 or '0' not in [ln.strip() for ln in aout.splitlines()]:
                        kind, _det = self.core.classify_windows_accel_failure(aout)
                        if kind == 'whpx_missing':
                            self._set_notice(
                                f'Đã cài xong {mode_label} — Cần bật ảo hóa Windows (WHPX)',
                                'Windows máy này chưa bật Windows Hypervisor Platform. Bấm "⚡ Bật ảo hóa tự động" bên phải (chọn Yes), chạy xong khởi động lại Windows 1 lần là dùng được ngay!',
                                action_label='⚡ Bật ảo hóa tự động',
                                action_id='fix_whpx',
                            )
                        else:
                            self._set_notice(
                                f'Đã cài xong {mode_label} — Cần bật ảo hóa trong BIOS',
                                'CPU chưa mở ảo hóa VT-x / AMD SVM trong BIOS. Bấm "📖 Xem hướng dẫn" bên phải để bật trong 1 phút.',
                                action_label='📖 Xem hướng dẫn',
                                action_id='open_whpx_guide',
                            )
                        shown_whpx_prompt = True
            if not shown_whpx_prompt:
                self._set_notice('Tải hoàn tất', f'Đã cài đặt xong thành phần {mode_label}. Bấm ▶ trên máy ảo để khởi động!')
        except Exception as error:
            if self.sdk_setup_cancel.is_set():
                self._set_notice('Đã hủy tải', 'Bạn có thể bấm ▶ để tiếp tục tải lại bất cứ lúc nào.')
            else:
                self._set_notice(f'Lỗi tải {mode_label}', str(error))
        finally:
            with self.lock:
                self.sdk_setup_active = False

    def check_updates_manual(self):
        self._set_notice('Đang kiểm tra cập nhật…', 'Đang kết nối vietdroid.com…')
        threading.Thread(target=self._check_updates, args=(False,), daemon=True).start()
        return {'ok': True}

    def _check_updates(self, silent=True):
        try:
            import updater
            release = updater.check_for_update(self.core.APP_VERSION)
        except Exception as error:
            if not silent:
                self._set_notice('Không kiểm tra được cập nhật', str(error))
            return
        if release is None:
            if not silent:
                self._set_notice('Đã là bản mới nhất', f'VietDroid v{self.core.APP_VERSION} là phiên bản mới nhất.')
            return
        with self.lock:
            self.update_release = release
            if self.update_prompted_version != release.version or not silent:
                self.pending_update_prompt = {
                    'version': release.version,
                    'notes': release.notes,
                }
            self._set_notice(
                f'Có phiên bản mới {release.version}',
                release.notes or 'Bấm Cập nhật ngay để nâng cấp VietDroid.',
                action_label='Cập nhật ngay',
                action_id='install_update',
            )

    def install_update(self):
        with self.lock:
            rel = self.update_release
            if not rel or self.sdk_setup_active:
                return {'ok': False}
            self.sdk_setup_active = True
            self.sdk_setup_cancel.clear()
            self.sdk_setup_title = f'Đang tải VietDroid {rel.version}…'
            self.sdk_setup_detail = 'Đang tải bộ cài và xác thực chữ ký Ed25519…'
            self.sdk_setup_percent = 5.0

        def worker():
            try:
                import updater

                def on_prog(title, detail, fraction):
                    with self.lock:
                        self.sdk_setup_title = str(title)
                        self.sdk_setup_detail = str(detail)
                        self.sdk_setup_percent = max(0.0, min(100.0, float(fraction) * 100.0))

                installer = updater.download_update(
                    rel,
                    self.core.DATA / 'updates',
                    self.sdk_setup_cancel,
                    on_prog,
                )
                self._set_notice('Đang cài đặt bản cập nhật…', 'VietDroid sẽ tự đóng và mở lại sau vài giây.')
                time.sleep(0.35)
                with contextlib.suppress(Exception):
                    self.keymapper.stop_all()
                for m in list(self.machines):
                    if m.running:
                        with contextlib.suppress(Exception):
                            m.stop()
                            m.reap()
                if not self._launch_update_installer(installer):
                    raise RuntimeError(
                        'Không mở được trình cài đặt bản mới (có thể bị hủy UAC hoặc Windows Defender chặn). '
                        'Hãy mở vietdroid.com/download/ để tải bản mới trực tiếp.'
                    )
                self.closing = True
                self.stop_poll.set()
                if self.core.IS_WINDOWS:
                    hwnd = self._host_hwnd()
                    if hwnd:
                        with contextlib.suppress(Exception):
                            self.core.USER32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE (async, zero deadlock)
                    time.sleep(0.7)
                    os._exit(0)
                elif self.window:
                    self.window.destroy()
            except Exception as error:
                self._set_notice('Lỗi cập nhật', str(error))
            finally:
                with self.lock:
                    self.sdk_setup_active = False

        threading.Thread(target=worker, daemon=True).start()
        return {'ok': True}

    def _poll_loop(self):
        while not self.stop_poll.wait(1.5):
            if self.closing:
                break
            try:
                queued = self.core.take_launch()
                if queued is not None:
                    self.start_machine(queued, False)
                for m in list(self.machines):
                    self._poll_one(m)
                self._sync_foreground_priorities()
            except Exception:
                pass

    def _sync_foreground_priorities(self):
        """P1: Dynamically boost active foreground VM (above_normal) and throttle background VMs (below_normal)."""
        if not self.core.IS_WINDOWS:
            return
        active = [
            m for m in list(self.machines)
            if m.running and m.process is not None and not m.eco_mode and not getattr(m, 'headless_task', False)
        ]
        if len(active) < 2:
            return
        fg = int(getattr(self.core.USER32.GetForegroundWindow(), 'value', self.core.USER32.GetForegroundWindow()) or 0)
        if not fg:
            return
        any_vm_fg = False
        hwnd_map = {}
        for m in active:
            w = m.window_handle()
            wi = int(getattr(w, 'value', w) or 0) if w else 0
            hwnd_map[m.index] = wi
            if wi and wi == fg:
                any_vm_fg = True
        if not any_vm_fg:
            return
        for m in active:
            target_prio = 'above_normal' if hwnd_map.get(m.index) == fg else 'below_normal'
            if getattr(m, '_applied_priority', None) != target_prio:
                self.core._set_process_priority(m.process, target_prio)
                m._applied_priority = target_prio

    def _poll_one(self, machine):
        if machine.busy or getattr(machine, 'headless_task', False) or machine.process is None:
            return
        if not machine.running:
            exit_code = machine.process.returncode
            failed = exit_code != 0 or machine.qemu_abort_logged()
            can_gpu_fallback = failed and machine.is_gpu_crash_recoverable(exit_code)
            self.keymapper.stop_machine(machine.index)
            machine.reap()
            with self.lock:
                self._ram_cache.pop(machine.index, None)
                self._action_msg.pop(machine.index, None)
            if can_gpu_fallback:
                fallback_gfx = 'Kết xuất bằng CPU' if self.core.IS_MACOS else 'Phần mềm ổn định (SwANGLE - CPU)'
                with self.lock:
                    machine.gpu_fallback_tried = True
                    machine.graphics = fallback_gfx
                    self._save_machines()
                machine.status = (
                    'Đang tự chuyển sang đồ họa ổn định…',
                    f'Driver GPU máy tính không tương thích — VietDroid đã tự chuyển sang {fallback_gfx} và đang khởi động lại.',
                )
                self.start_machine(machine.index, True)
                return
            if failed:
                log_hint = machine.failure_hint(exit_code)
                path_issue = _unsafe_emu_path_reason(machine.avd_home) or _unsafe_emu_path_reason(self.sdk)
                if log_hint:
                    fail_detail = log_hint
                elif path_issue:
                    fail_detail = f'{path_issue} (xem Nhật ký).'
                else:
                    fail_detail = 'Thử đổi Đồ họa sang Phần mềm ổn định (SwANGLE - CPU) hoặc xem Nhật ký.'
                machine.status = ('Android thoát do lỗi', fail_detail)
            else:
                machine.status = ('Đã dừng', 'Bấm ▶ để khởi động lại.')
            return
        ram_mb = machine.memory_usage_mb()
        if ram_mb > 0:
            with self.lock:
                self._ram_cache[machine.index] = ram_mb
        if not machine.abort_cleanup_attempted and machine.qemu_abort_logged():
            machine.abort_cleanup_attempted = True
            self.work.submit(machine.close_aborted_qemu)
            return
        window = machine.window_handle()
        if window:
            machine.update_window_title(window)
            if not machine.window_centered:
                area = self._host_work_area()
                if area is not None:
                    machine.center_window(window, area)
            if self.core.IS_WINDOWS and not machine.is_tv:
                self.keymapper.ensure_session(machine)
        if not machine.booted and machine.probe is None:
            machine.probe = self.work.submit(machine.ready)
        elif machine.probe is not None and machine.probe.done():
            try:
                readiness = machine.probe.result()
            except OSError:
                readiness = 'starting'
            machine.probe = None
            if readiness == 'ready':
                machine.booted = True
                machine.gpu_fallback_tried = False
                if self.core.IS_WINDOWS:
                    emu_win = machine.window_handle()
                    if emu_win:
                        with contextlib.suppress(Exception):
                            self.core.USER32.RedrawWindow(emu_win, None, None, 0x0481)
                if self.core.IS_WINDOWS and not machine.is_tv:
                    self.keymapper.ensure_session(machine)
                if machine.auto_clean_ram and machine.last_ram_clean == 0.0:
                    machine.last_ram_clean = time.monotonic()
                def _warm_cache(_m=machine):
                    time.sleep(2.0)
                    if _m.running and _m.booted:
                        with contextlib.suppress(Exception):
                            _m.apply_performance_tuning()
                        if not _m.is_tv:
                            with contextlib.suppress(Exception):
                                _m.command('emu', 'avd', 'hostmicon', timeout=4)
                    # P0: Defer heavy app-list disk scan by 25s post-boot (and skip if cache < 24h fresh)
                    cache_file = _m._apps_cache_file
                    cache_fresh = False
                    with contextlib.suppress(OSError):
                        if cache_file.is_file() and (time.time() - cache_file.stat().st_mtime) < 86400:
                            cache_fresh = True
                    if cache_fresh:
                        return
                    for _ in range(23):
                        if self.closing or not _m.running or not _m.booted:
                            return
                        time.sleep(1.0)
                    if _m.running and _m.booted:
                        with contextlib.suppress(Exception):
                            _m.list_installed_apps_detailed()
                self.work.submit(_warm_cache)
                gpu_check = machine.detect_actual_gpu_mode()
                if gpu_check == 'cpu_fallback':
                    machine.status = (
                        '⚠ Đang chạy đồ họa CPU (chậm)',
                        'Emulator tự hạ về CPU do driver GPU — hãy cập nhật driver card màn hình hoặc đổi sang GPU của máy.',
                    )
                elif machine.proxy_mode != 'none' and machine.proxy_bridge is not None:
                    geo = machine.proxy_geo or {}
                    geo_tag = ' · '.join(p for p in (geo.get('country'), geo.get('timezone')) if p)
                    geo_str = f' ({geo_tag})' if geo_tag else ''
                    machine.status = (
                        f'Android sẵn sàng · Proxy{geo_str}',
                        'Đã bật chống rò rỉ QUIC/UDP + đồng bộ múi giờ & GPS theo IP Proxy.',
                    )
                elif machine.root_mode:
                    machine.status = ('Android Root sẵn sàng', 'Đã bật quyền Root (adb root & su).')
                else:
                    machine.status = ('Android sẵn sàng', 'Mở CH Play hoặc cài APK trực tiếp.')
            elif readiness == 'waiting':
                machine.status = ('Android đang chậm phản hồi', 'Bấm Wait trong cửa sổ Android để tiếp tục.')
            elif time.monotonic() - machine.started > 120:
                machine.status = ('Đang chờ Android', 'Thử đổi Đồ họa sang Phần mềm ổn định (SwANGLE - CPU) hoặc chọn Treo nhiều máy.')
        elif machine.booted and (machine.auto_clean_ram or machine.eco_mode):
            now = time.monotonic()
            if machine.last_ram_clean == 0.0:
                machine.last_ram_clean = now
            elif now - machine.last_ram_clean >= 1800:
                machine.last_ram_clean = now
                self.work.submit(self._auto_clean_worker, machine)

    def _auto_clean_worker(self, machine):
        with contextlib.suppress(Exception):
            ok, msg = machine.clean_ram()
            if ok:
                with self.lock:
                    self._action_msg[machine.index] = f'Tự động: {msg}'

    def _launch_update_installer(self, installer):
        if installer is None or not Path(installer).is_file():
            return False
        installer = Path(installer)
        if self.core.IS_WINDOWS:
            params = '/SP- /SILENT /CLOSEAPPLICATIONS /LAUNCHAFTERUPDATE'
            verb = 'open'
            if getattr(sys, 'frozen', False):
                install_dir = Path(sys.executable).resolve().parent
                params += f' /DIR="{install_dir}"'
                # Elevate cleanly via UAC if installed in a protected folder like C:\Program Files\VietDroid
                probe = install_dir / '.vietdroid_update_probe'
                try:
                    probe.write_bytes(b'ok')
                    probe.unlink(missing_ok=True)
                except OSError:
                    verb = 'runas'
            try:
                rc = ctypes.windll.shell32.ShellExecuteW(
                    None,
                    verb,
                    str(installer),
                    params,
                    str(installer.parent),
                    1,
                )
                return int(rc) > 32
            except OSError:
                return False
        if self.core.IS_MACOS:
            try:
                subprocess.Popen(['open', str(installer)])
                return True
            except OSError:
                return False
        if self.core.IS_LINUX:
            try:
                import updater
                return updater.launch_linux_installer(installer)
            except Exception:
                return False
        return False

    def get_i18n(self):
        return self.core.i18n.get_ui_bundle()

    def set_language(self, code):
        self.core.i18n.set_language(code, self.core.DATA)
        return self.core.i18n.get_ui_bundle()

    def list_webcams(self, force=False):
        if force or self._webcams_cache is None or not self._webcams_cache:
            self._webcams_cache = self.core.list_pc_webcams(self.sdk)
        return list(self._webcams_cache)

    def arrange_windows(self, mode='grid'):
        with self.lock:
            machines = list(self.machines)
        ok, msg = self.core.arrange_running_windows(machines, mode=mode, anchor_hwnd=self._host_hwnd())
        self._set_notice('Sắp xếp cửa sổ' if ok else 'Chưa sắp xếp được', msg)
        return {'ok': ok, 'message': msg}

    def push_files(self, index, file_paths=None):
        with self.lock:
            m = self._find_machine(int(index))
            if not m or not m.running or not m.booted or m.busy:
                return {'ok': False, 'message': 'Hãy khởi động máy ảo trước khi đẩy file.'}
        paths = list(file_paths) if file_paths else []
        if not paths and self.window:
            dlg_open = webview.FileDialog.OPEN if hasattr(webview, 'FileDialog') else webview.OPEN_DIALOG
            picked = self.window.create_file_dialog(dlg_open, allow_multiple=True)
            if picked:
                paths = list(picked) if isinstance(picked, (list, tuple)) else [picked]
        if not paths:
            return {'ok': False}
        with self.lock:
            self._action_msg[m.index] = f'Đang chuyển {len(paths)} tệp vào máy ảo…'

        def worker():
            try:
                _ok, msg = m.push_files(paths)
                with self.lock:
                    self._action_msg[m.index] = msg
            except Exception as exc:
                with self.lock:
                    self._action_msg[m.index] = f'Lỗi chuyển file: {exc}'

        self.work.submit(worker)
        return {'ok': True, 'message': f'Đang chuyển {len(paths)} tệp…'}

    def batch_action(self, action, ids, opts=None):
        opts = opts or {}
        id_list = [int(x) for x in (ids or [])]
        if not id_list:
            return {'ok': False}
        if action == 'start':
            max_wait_s = max(12, min(45, int(opts.get('max_wait_s', 30))))

            def _staggered():
                started = 0
                stopped_low_ram = False
                targets = [self._find_machine(i) for i in id_list]
                targets = [m for m in targets if m and not m.running and not m.busy]
                total = len(targets)
                for pos, m in enumerate(targets, 1):
                    if self.closing:
                        break
                    # P0: Resource-aware sequential boot — check Windows Commit RAM before each VM
                    mem_st = self.core.host_memory_status()
                    prof = self.core.PROFILES.get(m.profile) or self.core.PROFILES['Mượt']
                    need_mb = m.allocated_memory(prof) + 350
                    avail_commit = mem_st.get('avail_commit_mb', 0)
                    avail_phys = mem_st.get('avail_phys_mb', 0)
                    if avail_commit > 0 and avail_phys > 0 and avail_phys < 1536 and avail_commit < need_mb:
                        stopped_low_ram = True
                        break
                    self._set_notice(
                        f'Khởi động tuần tự ({pos}/{total})',
                        f'Đang mở "{m.name}" — chờ máy ổn định rồi mới mở máy tiếp theo để tránh nghẽn CPU/ổ cứng…',
                    )
                    res = self.start_machine(m.index, False)
                    if not (res and res.get('ok')):
                        continue
                    started += 1
                    if pos < total:
                        # Wait until this VM finishes booting (or stops, or max_wait_s) before launching next
                        deadline = time.monotonic() + max_wait_s
                        while time.monotonic() < deadline and not self.closing:
                            time.sleep(1.0)
                            if m.booted or (not m.running and not m.busy):
                                break
                        if not self.closing:
                            time.sleep(2.0)
                if stopped_low_ram:
                    self._set_notice(
                        'Đã tạm dừng khởi động hàng loạt (RAM thấp)',
                        f'Đã mở {started}/{total} máy ảo. Dừng mở thêm để tránh tràn RAM làm đơ Windows.',
                    )
                else:
                    self._set_notice('Khởi động hàng loạt', f'Đã khởi động tuần tự an toàn {started}/{total} máy ảo.')

            threading.Thread(target=_staggered, daemon=True).start()
            return {'ok': True}
        if action == 'stop':
            for idx in id_list:
                self.stop_machine(idx)
            self._set_notice('Dừng hàng loạt', f'Đang dừng {len(id_list)} máy ảo đã chọn.')
            return {'ok': True}
        if action == 'clean_ram':
            for idx in id_list:
                self.clean_ram(idx)
            return {'ok': True}
        if action == 'install_apk':
            if not self.window:
                return {'ok': False}
            dlg_open = webview.FileDialog.OPEN if hasattr(webview, 'FileDialog') else webview.OPEN_DIALOG
            picked = self.window.create_file_dialog(dlg_open, file_types=('Android Packages (*.apk;*.xapk;*.apkm;*.apks)', 'Tất cả tệp (*.*)'))
            if not picked:
                return {'ok': False}
            apk = picked[0] if isinstance(picked, (list, tuple)) else picked

            def _batch_apk():
                ok_n, fail_n = 0, 0
                for idx in id_list:
                    m = self._find_machine(idx)
                    if m and m.running and m.booted:
                        try:
                            m.install(apk)
                            ok_n += 1
                        except Exception:
                            fail_n += 1
                self._set_notice('Cài APK hàng loạt', f'Đã cài {Path(apk).name}: thành công {ok_n} máy, lỗi/chưa chạy {fail_n} máy.')

            self.work.submit(_batch_apk)
            return {'ok': True}
        if action == 'set_tags':
            tags = [x.strip()[:24] for x in str(opts.get('tags_csv', '')).split(',') if x.strip()][:8]
            with self.lock:
                for idx in id_list:
                    m = self._find_machine(idx)
                    if m:
                        m.tags = list(tags)
                self._save_machines()
            self._set_notice('Đã cập nhật nhãn', f'Đã gắn nhãn cho {len(id_list)} máy.')
            return {'ok': True}
        if action == 'assign_proxies':
            mode = str(opts.get('mode', 'http')).strip().lower()
            if mode not in self.core.PROXY_MODE_LABELS:
                mode = 'http'
            lines = [str(x).strip() for x in (opts.get('lines') or []) if str(x).strip()]
            updated = 0
            with self.lock:
                for i, idx in enumerate(id_list):
                    m = self._find_machine(idx)
                    if not m or m.running:
                        continue
                    if mode == 'none':
                        m.proxy_mode = 'none'
                        m.proxy_address = ''
                        updated += 1
                    elif i < len(lines):
                        m.proxy_mode = mode
                        m.proxy_address = lines[i]
                        updated += 1
                self._save_machines()
            self._set_notice('Phân bổ Proxy hàng loạt', f'Đã cập nhật Proxy cho {updated}/{len(id_list)} máy đang dừng.')
            return {'ok': True}
        return {'ok': False}

    def sync_check(self, master_id, slave_ids):
        m = self._find_machine(int(master_id))
        if not m or not m.running:
            return {'ok': False, 'error': 'Máy chính chưa chạy.'}
        m_info = m.get_screen_info()
        s_infos = []
        for sid in (slave_ids or []):
            sm = self._find_machine(int(sid))
            if sm and sm.running and sm.booted and sm.index != m.index:
                s_infos.append(sm.get_screen_info())
        return self.core.multi_sync.check_sync_compatibility(m_info, s_infos)

    def sync_start(self, master_id, slave_ids, random_delay_ms=0, random_jitter_px=0):
        m = self._find_machine(int(master_id))
        if not m or not m.running:
            return {'ok': False, 'error': 'Máy chính chưa chạy.'}
        m_info = m.get_screen_info()
        slaves = []
        for sid in (slave_ids or []):
            sm = self._find_machine(int(sid))
            if sm and sm.running and sm.booted and sm.index != m.index:
                slaves.append(sm.get_screen_info())
        try:
            st = self.multi_sync.start(
                m.index, m_info['hwnd'], m.adb, slaves,
                random_delay_ms=random_delay_ms, random_jitter_px=random_jitter_px,
            )
            self._set_notice('Đang bật Đồng bộ thao tác', f'Máy chính “{m.name}” → {len(slaves)} máy phụ (trễ ngẫu nhiên 0–{st["random_delay_ms"]}ms).')
            return {'ok': True, 'status': st}
        except Exception as exc:
            self._set_notice('Không bật được Đồng bộ', str(exc))
            return {'ok': False, 'error': str(exc)}

    def sync_stop(self):
        self.multi_sync.stop()
        self._set_notice('Đã dừng Đồng bộ', 'Đã tắt đồng bộ thao tác nhiều máy.')
        return {'ok': True}

    def macro_status(self):
        return self.macros.status()

    def macro_record_start(self, machine_id):
        m = self._find_machine(int(machine_id))
        if not m or not m.running:
            return {'ok': False, 'error': 'Máy ảo chưa chạy.'}
        info = m.get_screen_info()
        try:
            st = self.macros.start_recording(m.index, info['hwnd'])
            self._set_notice('Đang ghi Macro', f'Hãy thao tác trên cửa sổ “{m.name}”, xong bấm lại 🎬 Macro → Lưu bản ghi.')
            return {'ok': True, 'status': st}
        except Exception as exc:
            self._set_notice('Không ghi được Macro', str(exc))
            return {'ok': False, 'error': str(exc)}

    def macro_record_stop(self, save_name):
        saved_id, count = self.macros.stop_recording(save_name=save_name)
        if saved_id:
            self._set_notice('Đã lưu Macro', f'Đã lưu kịch bản “{save_name}” ({count} thao tác).')
        return {'ok': bool(saved_id), 'id': saved_id, 'count': count}

    def macro_play(self, macro_id, target_ids, loops=1, random_delay_ms=40, random_jitter_px=2):
        # If Multi-Sync is active and master is targeted, automatically fan out to synced slaves too!
        ids = list(dict.fromkeys(int(x) for x in (target_ids or [])))
        if self.multi_sync.active and self.multi_sync.master_id in ids:
            for sid in self.multi_sync.slave_ids:
                if sid not in ids:
                    ids.append(sid)
        targets = []
        adb_path = None
        for mid in ids:
            m = self._find_machine(mid)
            if m and m.running and m.booted:
                targets.append(m.get_screen_info())
                adb_path = m.adb
        if not targets or not adb_path:
            return {'ok': False, 'error': 'Không có máy ảo đang chạy nào để phát Macro.'}
        try:
            st = self.macros.play_macro(
                macro_id, adb_path, targets,
                loops=loops, random_delay_ms=random_delay_ms, random_jitter_px=random_jitter_px,
            )
            self._set_notice('Đang chạy Macro nền', f'Đang phát “{st["playing_name"]}” trên {len(targets)} máy (không chiếm chuột PC).')
            return {'ok': True, 'status': st}
        except Exception as exc:
            self._set_notice('Lỗi chạy Macro', str(exc))
            return {'ok': False, 'error': str(exc)}

    def macro_stop(self):
        self.macros.stop_play()
        self._set_notice('Đã dừng Macro', 'Đã dừng phát kịch bản Macro.')
        return {'ok': True}

    def macro_delete(self, macro_id):
        ok = self.macros.delete_macro(macro_id)
        return {'ok': ok}

    def mcp_status(self):
        return self.mcp_http.status()

    def mcp_toggle(self, enabled):
        try:
            st = self.mcp_http.start() if bool(enabled) else self.mcp_http.stop()
            self._set_notice('MCP Server', f'Đã bật MCP nội bộ tại {st["url"]}' if st['running'] else 'Đã tắt MCP HTTP nội bộ.')
            return {'ok': True, 'status': st}
        except Exception as exc:
            self._set_notice('Lỗi MCP Server', str(exc))
            return {'ok': False, 'error': str(exc)}

    def mcp_toggle_machine(self, index, enabled):
        with self.lock:
            m = self._find_machine(int(index))
            if not m:
                return {'ok': False, 'error': 'Không tìm thấy máy ảo.'}
            m.mcp_enabled = bool(enabled)
            self._save_machines()
            any_enabled = any(getattr(x, 'mcp_enabled', False) for x in self.machines)
            vm_name = m.name
        try:
            cur_running = bool(self.mcp_http.status().get('running'))
            if any_enabled and not cur_running:
                st = self.mcp_http.start()
            elif not any_enabled and cur_running:
                st = self.mcp_http.stop()
            else:
                st = self.mcp_http.status()
            if enabled:
                self._set_notice('MCP Server', f'Đã bật quyền AI (MCP) cho máy "{vm_name}" ({st["url"]}).')
            else:
                msg = f'Đã tắt quyền AI (MCP) cho máy "{vm_name}".'
                if not any_enabled:
                    msg += ' Đã tự động tắt MCP HTTP nội bộ.'
                self._set_notice('MCP Server', msg)
            return {'ok': True, 'mcp_enabled': bool(enabled), 'status': st}
        except Exception as exc:
            self._set_notice('Lỗi MCP Server', str(exc))
            return {'ok': False, 'error': str(exc)}

    def mcp_config(self):
        st = self.mcp_http.status()
        exe = sys.executable if getattr(sys, 'frozen', False) else str(self.core.APP_DIR / 'VietDroid.pyw')
        stdio_cfg = {
            'mcpServers': {
                'vietdroid': (
                    {'command': exe, 'args': ['--mcp']}
                    if getattr(sys, 'frozen', False)
                    else {'command': sys.executable, 'args': [exe, '--mcp']}
                )
            }
        }
        http_cfg = {
            'mcpServers': {
                'vietdroid-http': {
                    'url': st['url'],
                    'headers': {'Authorization': f'Bearer {st["token"]}'},
                }
            }
        }
        return {
            **st,
            'stdio_json': json.dumps(stdio_cfg, ensure_ascii=False, indent=2),
            'http_json': json.dumps(http_cfg, ensure_ascii=False, indent=2),
        }

    # --- Live GUI Backend Adapter for Local MCP HTTP Server ---
    def _mcp_find(self, ref):
        low = str(ref).strip().lower()
        with self.lock:
            for m in self.machines:
                if str(m.index) == low or m.name.lower() == low or m.device.lower() == low:
                    if not getattr(m, 'mcp_enabled', False):
                        raise PermissionError(f'MCP chưa được bật cho máy "{m.name}". Hãy mở VietDroid -> Điều khiển nhanh -> MCP để bật quyền cho máy này.')
                    return m
        raise ValueError(f'Machine not found: {ref}')

    def mcp_list_machines(self):
        with self.lock:
            return [
                {
                    'index': m.index, 'name': m.name, 'model': m.model.name,
                    'android_api': m.api_level, 'running': m.running, 'booted': m.booted,
                    'serial': m.serial or '', 'tags': list(m.tags), 'proxy': m.proxy_mode,
                }
                for m in self.machines
                if getattr(m, 'mcp_enabled', False)
            ]

    def mcp_start_machine(self, ref):
        m = self._mcp_find(ref)
        self.start_machine(m.index, False)
        return f'Starting {m.name}...'

    def mcp_stop_machine(self, ref):
        m = self._mcp_find(ref)
        self.stop_machine(m.index)
        return f'Stopping {m.name}...'

    def mcp_restart_machine(self, ref):
        m = self._mcp_find(ref)
        self.start_machine(m.index, True)
        return f'Restarting {m.name}...'

    def mcp_screenshot_bytes(self, ref):
        return self._mcp_find(ref).capture_screenshot_bytes()

    def mcp_dump_ui_xml(self, ref):
        return self._mcp_find(ref).dump_ui_xml()

    def mcp_tap(self, ref, x, y):
        m = self._mcp_find(ref)
        m.require_connection()
        m.command('shell', 'input', 'tap', str(x), str(y), timeout=5)
        return f'Tapped ({x}, {y}) on {m.name}.'

    def mcp_swipe(self, ref, x1, y1, x2, y2, dur):
        m = self._mcp_find(ref)
        m.require_connection()
        m.command('shell', 'input', 'swipe', str(x1), str(y1), str(x2), str(y2), str(max(40, dur)), timeout=8)
        return f'Swiped on {m.name}.'

    def mcp_input_text(self, ref, text):
        m = self._mcp_find(ref)
        m.input_utf8_text(text)
        return f'Input text on {m.name}.'

    def mcp_press_key(self, ref, kc):
        m = self._mcp_find(ref)
        m.require_connection()
        m.command('shell', 'input', 'keyevent', str(kc), timeout=5)
        return f'Pressed keycode {kc} on {m.name}.'

    def mcp_shake_device(self, ref, enabled):
        m = self._mcp_find(ref)
        if enabled:
            m.start_shaking()
        else:
            m.stop_shaking()
        return f'Shake={enabled} on {m.name}.'

    def mcp_rotate_screen(self, ref):
        m = self._mcp_find(ref)
        m.rotate_display()
        return f'Rotated {m.name}.'

    def mcp_list_apps(self, ref):
        return self._mcp_find(ref).list_third_party_apps()

    def mcp_launch_app(self, ref, pkg):
        return self._mcp_find(ref).launch_package(pkg)

    def mcp_stop_app(self, ref, pkg):
        return self._mcp_find(ref).stop_package(pkg)

    def mcp_open_url(self, ref, url):
        return self._mcp_find(ref).open_url_in_android(url)

    def mcp_install_apk(self, ref, apk_path):
        self._mcp_find(ref).install(apk_path)
        return f'Installed {Path(apk_path).name}.'

    def shutdown(self):
        self.closing = True
        self.stop_poll.set()
        with contextlib.suppress(Exception):
            self.multi_sync.stop()
        with contextlib.suppress(Exception):
            self.macros.stop_recording()
            self.macros.stop_play()
        with contextlib.suppress(Exception):
            self.clipboard_svc.stop()
        with contextlib.suppress(Exception):
            self.mcp_http.stop()
        with contextlib.suppress(Exception):
            self.keymapper.stop_all()
        for m in list(self.machines):
            if m.running:
                with contextlib.suppress(Exception):
                    m.stop()
                    m.reap()
        self.work.shutdown(wait=False)
        installer = self.update_installer
        self.update_installer = None
        if installer is not None:
            self._launch_update_installer(installer)


def _current_work_area(core):
    if core.IS_WINDOWS:
        try:
            hwnd = core.USER32.FindWindowW(None, 'VietDroid')
            mon = core.display_monitor(hwnd) if hwnd else core.display_monitor(None)
            if mon:
                info = core.MonitorInfo(ctypes.sizeof(core.MonitorInfo))
                if core.USER32.GetMonitorInfoW(mon, ctypes.byref(info)):
                    return info.work
            rect = core.wintypes.RECT()
            if core.USER32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):  # SPI_GETWORKAREA
                return rect
        except Exception:
            pass
    try:
        screens = webview.screens
        if screens:
            s = screens[0]
            return core.SimpleRect(0, 0, int(s.width), int(s.height))
    except Exception:
        pass
    return None


def _brand_logo_html(core):
    for name in ('VietDroid.png', 'VietDroid-glow.png'):
        p = core.APP_DIR / name
        if p.is_file():
            try:
                b64 = base64.b64encode(p.read_bytes()).decode('ascii')
                return f'<img src="data:image/png;base64,{b64}" alt="VietDroid">'
            except OSError:
                pass
    return (
        '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="white" '
        'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="6" y="2.5" width="12" height="19" rx="3"/><path d="m9.5 9.5 2.5 5 2.5-5"/></svg>'
    )


_JS_API_METHODS = (
    'ack_update_prompt',
    'arrange_windows',
    'batch_action',
    'cancel_sdk_setup',
    'check_updates_manual',
    'clean_ram',
    'clear_notice',
    'compact_machine',
    'create_machine',
    'create_shortcut',
    'delete_machine',
    'export_machine',
    'get_catalog',
    'get_i18n',
    'get_state',
    'import_machine',
    'install_apk',
    'install_update',
    'list_machine_apps',
    'list_webcams',
    'macro_delete',
    'macro_play',
    'macro_record_start',
    'macro_record_stop',
    'macro_status',
    'macro_stop',
    'mcp_config',
    'mcp_status',
    'mcp_toggle',
    'mcp_toggle_machine',
    'open_guide',
    'open_keymap_editor',
    'open_log',
    'open_screenshots',
    'open_store',
    'open_url',
    'open_website',
    'pick_create_location',
    'pick_sdk',
    'push_files',
    'quick_control',
    'rename_machine',
    'run_banner_action',
    'set_language',
    'start_machine',
    'stop_machine',
    'sync_check',
    'sync_start',
    'sync_stop',
    'test_proxy',
    'toggle_eco',
    'toggle_keymap',
    'uninstall_machine_apps',
    'update_machine',
)


_DRIVE_FREE_CACHE = {}


def _drive_free_info(path):
    """Return (drive_label, free_gb) for a Windows/POSIX directory safely with a 30s cache."""
    key = str(path)
    now = time.monotonic()
    cached = _DRIVE_FREE_CACHE.get(key)
    if cached is not None and (now - cached[0]) < 30.0:
        return cached[1], cached[2]
    try:
        p = Path(path)
        probe = p
        while not probe.exists() and probe.parent != probe:
            probe = probe.parent
        free_gb = shutil.disk_usage(probe).free / (1024 ** 3)
        label = p.drive or str(probe)
        _DRIVE_FREE_CACHE[key] = (now, label, free_gb)
        return label, free_gb
    except OSError:
        return '', 0.0


def _unsafe_emu_path_reason(path):
    """Detect Windows path characters (bare drive root, commas, or non-ASCII Vietnamese) that break QEMU/Emulator."""
    text = str(path or '')
    if not text:
        return ''
    if os.name == 'nt':
        with contextlib.suppress(Exception):
            p = Path(text)
            if p.drive and p.parent == p:
                return f'Không thể lưu máy ảo trực tiếp ở thư mục gốc ổ đĩa ({p}). Hãy chọn thư mục con (vd: {p}VietDroid-AVD).'
    if ',' in text:
        return 'Đường dẫn chứa dấu phẩy (,) làm Android Emulator/QEMU lỗi. Hãy chọn thư mục không dấu phẩy (vd: E:\\VietDroid-AVD).'
    if any(ord(ch) > 127 for ch in text):
        return 'Đường dẫn chứa ký tự tiếng Việt có dấu dễ làm Android Emulator thoát lỗi. Hãy chọn thư mục không dấu (vd: E:\\VietDroid-AVD).'
    return ''


class _JsApiFacade:
    """Thin method-only facade passed as pywebview js_api.

    Prevents pywebview's recursive get_functions() introspector (running on a background thread)
    from walking bridge.window.native (WinForms AccessibilityObject COM deadlock!) or bridge.core (Tkinter).
    """

    def __init__(self, bridge):
        self._bridge = bridge
        for method_name in _JS_API_METHODS:
            setattr(self, method_name, getattr(bridge, method_name))


def run_liquid_glass_app(core, requested=None, auto_setup=False):
    launch_mon = core.display_monitor(None) if core.IS_WINDOWS else None
    bridge = LiquidGlassBridge(
        core,
        requested_machine=requested,
        auto_setup=auto_setup,
        launch_monitor=launch_mon,
    )
    js_api = _JsApiFacade(bridge)
    html = (
        HTML_TEMPLATE
        .replace('__BRAND_LOGO_HTML__', _brand_logo_html(core))
        .replace('__APP_VERSION__', core.APP_VERSION)
    )
    width, height = 1180, 760
    x, y = None, None
    area = None
    if core.IS_WINDOWS and launch_mon:
        info = core.MonitorInfo(ctypes.sizeof(core.MonitorInfo))
        if core.USER32.GetMonitorInfoW(launch_mon, ctypes.byref(info)):
            area = info.work
    if area is None:
        area = _current_work_area(core)
    if area is not None:
        scale = 1.0
        if core.IS_WINDOWS:
            with contextlib.suppress(Exception):
                # WinForms computes initial_x*scale using primary monitor DPI before moving to another monitor
                primary_mon = core.USER32.MonitorFromPoint(core.wintypes.POINT(0, 0), 1)
                mon_for_scale = launch_mon or primary_mon
                if mon_for_scale:
                    scale = max(1.0, core.monitor_dpi(mon_for_scale) / 96.0)
        logical_area = core.SimpleRect(
            int(round(area.left / scale)),
            int(round(area.top / scale)),
            int(round(area.right / scale)),
            int(round(area.bottom / scale)),
        )
        avail_w = max(920, int(logical_area.right - logical_area.left) - 40)
        avail_h = max(600, int(logical_area.bottom - logical_area.top) - 40)
        width = min(width, avail_w)
        height = min(height, avail_h)
        # On Windows, _enforce_host_window_center snaps to exact physical center on launch_mon after creation;
        # avoid passing x/y multiplied by wrong primary DPI on mixed-DPI multi-monitor setups.
        if not core.IS_WINDOWS:
            x, y = core.centered_position(logical_area, width, height)
    window = webview.create_window(
        'VietDroid',
        html=html,
        js_api=js_api,
        width=width,
        height=height,
        x=x,
        y=y,
        min_size=(920, 600),
        resizable=True,
        background_color='#070b14',
    )
    bridge.attach_window(window)
    storage_dir = core.DATA / 'webview2'
    with contextlib.suppress(OSError):
        storage_dir.mkdir(parents=True, exist_ok=True)
    try:
        webview.start(
            bridge.start_background_services,
            gui='edgechromium' if core.IS_WINDOWS else None,
            storage_path=str(storage_dir),
            debug=False,
        )
    finally:
        bridge.shutdown()
    return not bridge.webview_failed
