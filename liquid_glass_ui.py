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
    .modal-actions { display: flex; justify-content: flex-end; gap: 8px; }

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
        <div style="display:flex;align-items:center;gap:9px;flex-wrap:wrap;">
          <span class="brand-title">VietDroid</span>
          <span id="headerVersionPill" class="chip" style="color:#a5f3fc;border-color:rgba(103,232,249,0.42);background:rgba(34,211,238,0.14);font-weight:600;">v__APP_VERSION__</span>
          <span class="badge-free">FREE FOREVER</span>
          <span class="brand-sub">Android 14 &amp; 16 · CH Play · Tablet · TV</span>
        </div>
      </div>

      <div class="header-actions">
        <button id="btnToggleSlide" class="glass-btn-primary">
          <span id="btnSlideIcon" style="font-size:15px;line-height:1;">+</span>
          <span id="btnSlideLabel">Tạo máy mới</span>
        </button>
        <button id="btnImportBackup" class="glass-pill" style="color:#a7f3d0;border-color:rgba(52,211,153,0.38);" title="Khôi phục máy ảo từ tệp sao lưu .vdbak (giữ nguyên app, tài khoản &amp; IMEI)">📥 Nhập máy</button>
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
            </div>
            <div class="search-wrap">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
              <input id="machineSearch" type="text" placeholder="Tìm nhanh tên máy hoặc dòng máy…" class="glass-input search-input">
            </div>
          </div>

          <div class="glass-panel list-shell">
            <div class="list-header">
              <div>Thiết bị &amp; Tên máy</div>
              <div>Android / Màn hình</div>
              <div>Cấu hình</div>
              <div style="text-align:right;">Dung lượng</div>
              <div style="text-align:center;">Trạng thái</div>
              <div style="text-align:right;padding-right:4px;">Chạy / Cấu hình</div>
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
                    <span style="font-size:15px;font-weight:700;color:#ffffff;">Tạo máy ảo Android mới -</span>
                    <span id="createHeaderApiBadge" class="api-header-badge">Phiên bản Android 14</span>
                  </div>
                  <div style="font-size:11.5px;color:#cbd5e1;">Chọn dòng máy bên trái · Thiết lập phiên bản, ổ cứng, hiệu năng &amp; đồ họa bên phải</div>
                </div>
              </div>
              <span id="createCountBadge" class="glass-pill is-active" style="cursor:default;">122 dòng máy · Fake đầy đủ</span>
            </div>

            <div class="create-grid">
              <!-- Left: Category + Search + Scrollable Models -->
              <div class="create-left">
                <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
                  <span class="col-heading">1. Loại thiết bị &amp; dòng máy</span>
                  <span id="createCatHint" style="font-size:11px;color:#6ee7b7;"></span>
                </div>
                <div class="filter-group" id="createCatRow"></div>
                <input id="modelSearch" type="text" placeholder="Tìm nhanh: Galaxy S25, Tab S9, Pixel, Xiaomi, Sony TV…" class="glass-input" style="width:100%;">
                <div id="createModelGrid" class="model-grid"></div>
              </div>

              <!-- Right: Initial Setup -->
              <div class="glass-card create-right">
                <div class="col-heading">2. Thiết lập cấu hình ban đầu</div>

                <div class="field-block">
                  <label class="field-label">Tên máy của bạn</label>
                  <input id="newMachineName" type="text" class="glass-input" placeholder="Ví dụ: Máy chính, Tab giải trí…">
                </div>

                <div class="two-col-api">
                  <div id="createApiWrap" class="field-block">
                    <label class="field-label" style="color:#7dd3fc;">Phiên bản Android</label>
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
                    <label class="field-label">Ổ cứng (Bộ nhớ trong)</label>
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
                    <label class="field-label">Đồ họa</label>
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
                    <span>Âm thanh</span>
                    <button id="newToggleAudio" type="button" class="toggle-track is-on"><span class="toggle-thumb"></span></button>
                  </div>
                  <div id="newRootWrap" class="mini-toggle">
                    <span id="newRootLabel">Bật Root sẵn</span>
                    <button id="newToggleRoot" type="button" class="toggle-track"><span class="toggle-thumb"></span></button>
                  </div>
                  <div id="newTvRemoteNote" class="mini-toggle" style="display:none;color:#7dd3fc;font-size:11px;justify-content:flex-start;gap:6px;">
                    <span>🎮 Điều khiển TV: Phím mũi tên · Enter · Esc</span>
                  </div>
                </div>

                <div class="field-block">
                  <label class="field-label">Proxy riêng (tùy chọn)</label>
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
                    <span style="color:#cbd5e1;font-weight:600;flex-shrink:0;">Nơi lưu:</span>
                    <span id="createLocText" style="color:#94a3b8;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"></span>
                  </div>
                  <button id="btnPickCreateLoc" class="glass-pill" style="padding:3px 9px;font-size:11px;flex-shrink:0;">Đổi</button>
                </div>

                <div style="margin-top:auto;padding-top:8px;border-top:1px solid rgba(255,255,255,0.10);display:flex;flex-direction:column;gap:7px;">
                  <div style="display:flex;align-items:center;justify-content:space-between;font-size:12px;">
                    <span style="color:#94a3b8;">Dòng máy chọn:</span>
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
        <span>Dung lượng máy ảo: <strong id="totalDisk" style="color:#ffffff;">0 GB</strong></span>
        <span style="opacity:0.4;">|</span>
        <span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">SDK: <span id="sdkPathLabel" style="color:#a5f3fc;"></span></span>
      </div>
      <div style="display:flex;align-items:center;gap:12px;flex-shrink:0;">
        <a id="linkWebsite" href="#" style="color:#7dd3fc;text-decoration:none;font-weight:600;display:inline-flex;align-items:center;gap:4px;" title="Mở trang chủ vietdroid.com">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>
          <span>vietdroid.com</span>
        </a>
        <span style="opacity:0.35;">|</span>
        <span id="footerStatus" style="color:#6ee7b7;">● Sẵn sàng</span>
        <span id="versionLabel" style="color:#94a3b8;">v__APP_VERSION__</span>
      </div>
    </footer>
  </div>

  <!-- MODAL FOR RENAME / DELETE / UPDATE -->
  <div id="modalBackdrop" class="modal-backdrop">
    <div class="modal-box">
      <h3 id="modalTitle" class="modal-title"></h3>
      <p id="modalDesc" class="modal-desc"></p>
      <input id="modalInput" type="text" class="glass-input" style="display:none;width:100%;">
      <div id="modalActions" class="modal-actions"></div>
    </div>
  </div>

  <script>
    const PROFILE_HINTS = {
      'Treo nhiều máy': '2 nhân CPU · 3 GB RAM · 20 FPS · Tắt âm — Giảm ~67% tải CPU để treo 2–6 acc AFK cả ngày mà không bị văng game.',
      'Siêu nhẹ': '2 nhân CPU · 2 GB RAM · 30 Hz — Tiết kiệm RAM tối đa, phù hợp máy tính yếu (RAM ≤ 8 GB) mở app cơ bản.',
      'Mượt': '4 nhân CPU · 3 GB RAM · 45 Hz — Cân bằng mượt mà và ổn định cho đa số ứng dụng hằng ngày.',
      'Chơi game': '6 nhân CPU · 4 GB RAM · 60 Hz — Ưu tiên CPU cao & card rời, giữ FPS ổn định khi vào combat.',
      'Tối đa': 'Tối đa 8 nhân CPU · tới 12 GB RAM · 120 Hz — Đỉnh hiệu năng QEMU/WHPX cho PC mạnh chơi 1 máy.'
    };
    const TV_PROFILE_HINTS = {
      'Siêu nhẹ': 'TV HD 720p (1280×720) · 2 nhân · 2 GB RAM — Nhẹ máy, đủ xem YouTube, VTVgo, IPTV mượt.',
      'Mượt': 'TV Chuẩn HD 720p (1280×720 · 45 Hz) · 4 nhân · 3 GB RAM — Cân bằng mượt mà cho Android TV / Google TV.',
      'Chơi game': 'TV Full HD 1080p (1920×1080 · 60 Hz) · 6 nhân · 4 GB RAM — Sắc nét 1080p cho phim chất lượng cao.',
      'Tối đa': 'TV 4K / Độ phân giải gốc của dòng TV · tới 8 nhân / 12 GB RAM — Sắc nét cao nhất (cần máy tính khỏe).'
    };
    const TABLET_PROFILE_HINTS = {
      'Treo nhiều máy': 'Tablet Treo máy · 1024p · 20 FPS · 2 nhân · 3 GB RAM — Nhẹ CPU gấp 3 lần để treo nhiều Tablet AFK.',
      'Siêu nhẹ': 'Tablet ngang 1024p · 2 nhân · 2 GB RAM — Nhẹ máy, đọc báo/xem phim tiết kiệm RAM.',
      'Mượt': 'Tablet ngang 1280p · 4 nhân · 3 GB RAM · 45 Hz — Mượt mà, kích hoạt đủ giao diện chia 2 cột Tablet.',
      'Chơi game': 'Tablet Full HD 1920p · 6 nhân · 4 GB RAM · 60 Hz — Sắc nét, ưu tiên FPS cao cho game màn hình lớn.',
      'Tối đa': 'Độ phân giải gốc của Tablet · tới 8 nhân / 12 GB RAM · 120 Hz — Trải nghiệm đẹp và nhanh nhất.'
    };
    const PROFILE_OPTIONS_BY_KIND = {
      phone: [
        ['Treo nhiều máy', 'Treo nhiều máy · 20 FPS · 3 GB RAM (AFK)'],
        ['Siêu nhẹ', 'Siêu nhẹ · 2 nhân · 2 GB RAM'],
        ['Mượt', 'Mượt · 4 nhân · 3 GB RAM · 45 Hz'],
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
    function profileOptionsHtml(cat, selectedVal) {
      const kind = catGroup(cat);
      const opts = PROFILE_OPTIONS_BY_KIND[kind] || PROFILE_OPTIONS_BY_KIND.phone;
      const safeVal = opts.some(([val]) => val === selectedVal) ? selectedVal : 'Mượt';
      return opts.map(([val, lbl]) => `<option value="${val}" ${safeVal === val ? 'selected' : ''}>${lbl}</option>`).join('');
    }
    function profileHintText(cat, prof) {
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
    let expandedIndex = null;
    let activeFilter = 'all';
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
    let lastMachineDigest = '';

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
      { act: 'back', label: '◁', title: 'Quay lại (Back)' },
      { act: 'home', label: '○', title: 'Màn hình chính (Home)' },
      { act: 'recents', label: '▢', title: 'Đa nhiệm — ứng dụng gần đây', hideTv: true },
      { act: 'volume_down', label: '🔉 −', title: 'Giảm âm lượng' },
      { act: 'volume_up', label: '🔊 +', title: 'Tăng âm lượng' },
      { act: 'rotate', label: '↺ Xoay', title: 'Xoay màn hình 90° (ứng dụng khóa dọc sẽ giữ nguyên)', hideTv: true },
      { act: 'shake', label: '📳 Lắc', title: 'Lắc điện thoại (giả lập cảm biến gia tốc)', hideTv: true },
      { act: 'ontop', label: '📌 Ghim', title: 'Ghim cửa sổ máy ảo luôn nằm trên cùng (On-Top)', onlyWin: true },
      { act: 'screenshot', label: '📷 Chụp', title: 'Chụp màn hình lưu vào thư mục Pictures/VietDroid' },
      { act: 'power', label: '⏻', title: 'Nút nguồn — tắt / bật màn hình' }
    ];

    function renderQuickBar(m) {
      const ready = m.running && m.booted && !m.busy;
      const canOntop = m.running && !m.busy;
      const offTip = m.running ? 'Chờ máy ảo khởi động xong' : 'Khởi động máy ảo để dùng điều khiển nhanh';
      const btns = QUICK_BAR_ITEMS
        .filter(item => !(item.hideTv && m.is_tv) && !(item.onlyWin && !(STATE && STATE.ontop_supported)))
        .map(item => {
          const isShaking = item.act === 'shake' && m.running && m.shaking;
          const isPinned = item.act === 'ontop' && m.running && m.always_on_top;
          const enabled = item.act === 'ontop' ? canOntop : ready;
          const lbl = isShaking ? '📳 Đang lắc' : (isPinned ? '📌 Đang ghim' : item.label);
          const tip = isShaking
            ? 'Đang lắc liên tục — Bấm lần nữa để tắt'
            : (isPinned ? 'Đang ghim trên cùng — Bấm lần nữa để bỏ ghim' : (enabled ? item.title : offTip));
          const pinStyle = isPinned ? 'style="color:#fde68a;border-color:rgba(251,191,36,0.65);background:linear-gradient(135deg,rgba(245,158,11,0.34),rgba(217,119,6,0.38));"' : '';
          return `<button data-quick="${item.act}" data-mid="${m.index}" ${enabled ? '' : 'disabled'} ${pinStyle} class="glass-pill quick-btn ${(isShaking || isPinned) ? 'is-active' : ''}" title="${tip}">${lbl}</button>`;
        })
        .join('');
      return `
        <div class="drawer-left-card">
          <div class="col-heading">Điều khiển nhanh</div>
          <div class="quick-bar-grid">
            ${btns}
            <button data-open-shots="1" class="glass-pill quick-btn" title="Mở thư mục chứa ảnh đã chụp">📁 Ảnh chụp</button>
          </div>
        </div>
      `;
    }

    function isAlertText(text) {
      const s = String(text || '').toLowerCase();
      return /⚠|lỗi|cảnh báo|không đủ|không thể|không tìm|không tạo|không kiểm tra|thất bại|thoát do lỗi|chưa khởi động|chưa cài|chưa lưu|chưa xóa|chưa dừng|chưa tạo|chưa mở|chưa có|chậm phản hồi|hỏng|ngắt kết nối|thiếu|hãy chọn|nhập host/.test(s);
    }

    function showModal({ title, desc, inputVal, placeholder, buttons }) {
      const bd = document.getElementById('modalBackdrop');
      const tEl = document.getElementById('modalTitle');
      tEl.textContent = title || 'VietDroid';
      tEl.style.color = isAlertText(title) ? '#f87171' : '#ffffff';
      document.getElementById('modalDesc').innerHTML = linkifyVietDroid(desc || '');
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
          if (b.onClick) b.onClick(val);
        };
        act.appendChild(btn);
      });
      bd.classList.add('is-open');
    }

    function setSlide(toCreate) {
      isCreateSlide = toCreate;
      document.getElementById('slideTrack').classList.toggle('show-create', toCreate);
      document.getElementById('btnSlideIcon').textContent = toCreate ? '←' : '+';
      document.getElementById('btnSlideLabel').textContent = toCreate ? 'Danh sách máy' : 'Tạo máy mới';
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
        `${machines.length} máy ảo <span class="count-running">(${runningCount} đang chạy)</span>`;
      document.getElementById('totalDisk').textContent = STATE.total_disk_label || '0 GB';
      document.getElementById('sdkPathLabel').textContent = STATE.sdk_path || '';
      document.getElementById('versionLabel').textContent = `v${STATE.version || ''}`;
      document.getElementById('footerStatus').textContent = STATE.sdk_installed ? '● Sẵn sàng' : '● Chưa cài Android 14';
      document.getElementById('footerStatus').style.color = STATE.sdk_installed ? '#6ee7b7' : '#f87171';

      // Avoid clobbering focused inputs during background polling
      const activeEl = document.activeElement;
      const typingInsideList = activeEl && activeEl.closest && activeEl.closest('#machineList') && (activeEl.tagName === 'INPUT' || activeEl.tagName === 'SELECT');
      const digest = JSON.stringify({
        machines, expandedIndex, activeFilter, searchText, proxyStatusMap, compactStatusMap
      });
      if (!force && (typingInsideList || digest === lastMachineDigest)) return;
      lastMachineDigest = digest;

      const q = searchText.trim().toLowerCase();
      const filtered = machines.filter(m => {
        const okCat = activeFilter === 'all' || catGroup(m.category) === activeFilter;
        const okQ = !q || m.name.toLowerCase().includes(q) || m.model_label.toLowerCase().includes(q);
        return okCat && okQ;
      });

      const container = document.getElementById('machineList');
      if (!filtered.length) {
        container.innerHTML = `<div style="padding:36px;text-align:center;color:#94a3b8;">Không tìm thấy máy ảo nào phù hợp.</div>`;
        return;
      }

      container.innerHTML = filtered.map(m => {
        const isOpen = m.index === expandedIndex;
        const locked = m.running || m.busy;
        const pMsg = proxyStatusMap[m.index] || (m.proxy_mode === 'none' ? 'Chưa bật' : m.proxy_mode.toUpperCase());
        const cMsg = m.action_msg || m.compact_msg || compactStatusMap[m.index] || '';
        const km = m.keymap || {};
        const statusHtml = m.busy
          ? `<span class="status-busy">● Đang xử lý</span>`
          : (m.running ? `<span class="status-on">● Chạy</span>` : `<span class="status-off">Off</span>`);

        return `
          <div class="glass-card ${m.running ? 'is-running' : ''} ${isOpen ? 'is-expanded' : ''}">
            ${m.running ? '<div class="running-bar"></div>' : ''}
            <div class="machine-row" data-toggle-row="${m.index}">
              <div class="cell-device">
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
                <span class="chip">${esc(m.profile)}</span>
                ${m.running && m.ram_label ? `<span class="chip chip-ram">${esc(m.ram_label)}</span>` : ''}
                ${m.eco_mode ? '<span class="chip chip-eco">🌙 Eco</span>' : ''}
                ${m.running && m.always_on_top ? '<span class="chip chip-ontop">📌 On-Top</span>' : ''}
                ${km.active ? '<span class="chip chip-km">⌨ Phím</span>' : ''}
                ${m.root_mode ? '<span class="chip chip-root">Root</span>' : ''}
                ${m.proxy_mode !== 'none' ? `<span class="chip chip-proxy">${esc(m.proxy_mode.toUpperCase())}</span>` : ''}
              </div>
              <div class="cell-disk">
                <div class="used">${esc(m.disk_used_label)}</div>
                <div class="cap">/ ${m.storage_gb} GB</div>
              </div>
              <div class="cell-status">${statusHtml}</div>
              <div class="cell-actions">
                <button data-play="${m.index}" ${m.busy ? 'disabled' : ''} title="${m.running ? 'Dừng máy này' : 'Khởi động máy này'}" class="${m.running ? 'glass-btn-stop icon-btn' : 'glass-btn-start'}">
                  ${m.running
                    ? '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>'
                    : '<svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.14v14l11-7-11-7Z"/></svg>'}
                </button>
                <button data-expand="${m.index}" title="${isOpen ? 'Thu gọn cấu hình' : 'Mở cấu hình & thao tác'}" class="glass-pill btn-dots ${isOpen ? 'is-active' : ''}">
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
                      <div class="col-heading">Thao tác máy ảo</div>
                      <div class="drawer-actions-left">
                        ${!(m.root_mode && !m.is_tv) ? `<button data-act="playstore" data-mid="${m.index}" ${(!m.running || !m.booted || m.busy) ? 'disabled' : ''} class="glass-pill" title="${(!m.running || !m.booted) ? 'Chờ máy ảo khởi động xong để mở CH Play' : 'Mở Google Play Store trên máy ảo'}">▶ Mở CH Play</button>` : ''}
                        <button data-act="apk" data-mid="${m.index}" ${(!m.running || !m.booted || m.busy) ? 'disabled' : ''} class="glass-pill" title="${(!m.running || !m.booted) ? 'Chờ máy ảo khởi động xong để cài APK' : 'Cài đặt tệp .apk / .xapk / .apkm / .apks'}">↓ Cài APK</button>
                        ${(STATE.keymap_supported && !m.is_tv) ? `<button data-act="keymap" data-mid="${m.index}" ${(!m.running || m.busy) ? 'disabled' : ''} class="glass-pill ${(km.editing || km.active) ? 'is-active' : ''}" style="color:#e9d5ff;border-color:rgba(192,132,252,0.45);" title="Mở lớp phủ kéo thả phím chơi game (phím tắt F11)">⌨ Cài phím</button>` : ''}
                        <button data-act="clean_ram" data-mid="${m.index}" ${(!m.running || !m.booted || m.busy) ? 'disabled' : ''} class="glass-pill" style="color:#bae6fd;border-color:rgba(56,189,248,0.42);" title="Xả cache & dọn app nền giúp máy chạy mượt hơn">🧹 Dọn RAM</button>
                        ${!m.is_tv ? `<button data-act="eco" data-mid="${m.index}" ${(!m.running || !m.booted || m.busy) ? 'disabled' : ''} class="glass-pill ${m.eco_mode ? 'is-active' : ''}" style="color:#a7f3d0;border-color:rgba(52,211,153,0.42);" title="Tắt hiệu ứng chuyển cảnh, giảm sáng &amp; tự động dọn RAM mỗi 30 phút để treo game mượt cả ngày">🌙 ${m.eco_mode ? 'Đang Treo (Eco)' : 'Treo game (Eco)'}</button>` : ''}
                        <button data-act="compact" data-mid="${m.index}" ${m.busy ? 'disabled' : ''} class="glass-pill" style="color:#a7f3d0;border-color:rgba(52,211,153,0.4);">🗜 Thu gọn dung lượng</button>
                        <button data-act="backup" data-mid="${m.index}" ${(m.running || m.busy) ? 'disabled' : ''} class="glass-pill" style="color:#fde68a;border-color:rgba(252,211,77,0.42);" title="${m.running ? 'Dừng máy ảo trước khi sao lưu' : 'Xuất toàn bộ máy ảo (app, tài khoản, IMEI) thành 1 tệp .vdbak để cài lại Win hoặc chuyển máy khác'}">📦 Sao lưu</button>
                        <button data-act="coldboot" data-mid="${m.index}" ${m.busy ? 'disabled' : ''} class="glass-pill">↻ Khởi động lại</button>
                        <button data-act="rename" data-mid="${m.index}" ${m.busy ? 'disabled' : ''} class="glass-pill">✎ Đổi tên</button>
                        <button data-act="shortcut" data-mid="${m.index}" ${m.busy ? 'disabled' : ''} class="glass-pill">+ Desktop</button>
                      </div>
                      <div class="drawer-delete-row">
                        <button data-act="delete" data-mid="${m.index}" ${(m.running || m.busy) ? 'disabled' : ''} class="glass-btn-stop pill-btn">✕ Xóa máy</button>
                      </div>
                    </div>
                  </div>

                  <!-- RIGHT 2/3: Status Notice Box + Settings -->
                  <div class="drawer-right-col">
                    <div class="drawer-notice-box ${isAlertText(m.status_title + ' ' + m.status_detail) ? 'is-error' : ''}">
                      <div class="drawer-notice-main">
                        <span class="drawer-notice-dot ${m.running && m.booted ? 'is-running' : ''}"></span>
                        <span><strong>${esc(m.status_title)}</strong> — ${linkifyVietDroid(m.status_detail)}</span>
                      </div>
                      ${cMsg ? `<span class="drawer-notice-pill ${isAlertText(cMsg) ? 'is-error' : ''}">${linkifyVietDroid(cMsg)}</span>` : ''}
                    </div>

                    <div class="settings-grid">
                  <div class="settings-col">
                    <div class="col-heading">${m.is_tv ? 'Cấu hình hiển thị &amp; Đồ họa TV' : (m.category === 'tablet' ? 'Cấu hình Tablet &amp; Đồ họa' : 'Hiệu năng &amp; Đồ họa')}</div>

                    <div class="field-block">
                      <label class="field-label">${m.is_tv ? 'Chế độ hiển thị TV' : (m.category === 'tablet' ? 'Chế độ Tablet' : 'Chế độ hiệu năng')}</label>
                      <select data-field="profile" data-mid="${m.index}" ${locked ? 'disabled' : ''} class="glass-input">
                        ${profileOptionsHtml(m.category, m.profile)}
                      </select>
                      <p class="field-hint">${esc(profileHintText(m.category, m.profile))}</p>
                    </div>

                    <div class="field-block">
                      <label class="field-label">Đồ họa</label>
                      <select data-field="graphics" data-mid="${m.index}" ${locked ? 'disabled' : ''} class="glass-input">
                        <option value="GPU của máy" ${m.graphics === 'GPU của máy' ? 'selected' : ''}>GPU của máy (OpenGL ổn định)</option>
                        <option value="GPU của máy (Vulkan)" ${m.graphics === 'GPU của máy (Vulkan)' ? 'selected' : ''}>GPU của máy (Vulkan — Game 3D)</option>
                        <option value="Tự động" ${m.graphics === 'Tự động' ? 'selected' : ''}>Tự động</option>
                        <option value="Phần mềm ổn định (SwANGLE - CPU)" ${m.graphics === 'Phần mềm ổn định (SwANGLE - CPU)' ? 'selected' : ''}>Phần mềm ổn định (SwANGLE - CPU)</option>
                        <option value="Kết xuất bằng CPU" ${m.graphics === 'Kết xuất bằng CPU' ? 'selected' : ''}>Kết xuất bằng CPU (SwiftShader)</option>
                      </select>
                      <p class="field-hint">${esc(GRAPHICS_HINTS[m.graphics] || '')}</p>
                    </div>

                    <div class="field-block">
                      <label class="field-label">Bộ nhớ trong (Ổ cứng máy ảo)</label>
                      <select data-field="storage_gb" data-mid="${m.index}" ${locked ? 'disabled' : ''} class="glass-input">
                        <option value="8" ${m.storage_gb == 8 ? 'selected' : ''}>8 GB — ${m.is_tv ? 'Khuyên dùng cho TV xem phim/YouTube' : 'Nhẹ, dùng cho app cơ bản'}</option>
                        <option value="16" ${m.storage_gb == 16 ? 'selected' : ''}>16 GB (Khuyên dùng) — ${m.is_tv ? 'Thoải mái app TV &amp; giải trí' : 'Thoải mái app &amp; game'}</option>
                        <option value="32" ${m.storage_gb == 32 ? 'selected' : ''}>32 GB — Cài nhiều app/game dung lượng lớn</option>
                        <option value="64" ${m.storage_gb == 64 ? 'selected' : ''}>64 GB — Tối đa cho kho app rất nặng</option>
                      </select>
                      ${(!m.has_userdata && m.drive_free_gb > 0 && m.drive_free_gb < (m.storage_gb * 1.22))
                        ? `<p class="field-hint is-error">⚠ Ổ ${esc(m.drive_label)} hiện chỉ còn ${m.drive_free_gb.toFixed(1)} GB trống — không đủ cho mức bộ nhớ trong ${m.storage_gb} GB bạn đang chọn (giới hạn ổ cứng máy tính, không phải lỗi VietDroid). Hãy giảm xuống 16 GB hoặc 32 GB là chạy ngay (thực tế 8–16 GB đã dư dùng).</p>`
                        : `<p class="field-hint">${m.drive_free_gb > 0 ? `Ổ ${esc(m.drive_label)} còn trống <strong>${m.drive_free_gb.toFixed(1)} GB</strong> · ` : ''}Mức trần tối đa — dùng tới đâu mới chiếm ổ cứng thật tới đó. Gỡ app xong bấm <strong>Thu gọn dung lượng</strong> để trả trống về ổ cứng.</p>`}
                    </div>
                  </div>

                  <div class="settings-col right-col">
                    <div class="col-heading">${m.is_tv ? 'Tiện ích TV &amp; Proxy riêng' : 'Tiện ích &amp; Proxy riêng'}</div>

                    <div class="toggle-row">
                      <div>
                        <div class="toggle-title">Bật âm thanh</div>
                        <div class="toggle-sub">Xuất âm thanh Android ra loa máy tính (tắt để nhẹ máy hơn)</div>
                      </div>
                      <button data-toggle="audio" data-mid="${m.index}" ${locked ? 'disabled' : ''} type="button" class="toggle-track ${m.audio ? 'is-on' : ''}"><span class="toggle-thumb"></span></button>
                    </div>

                    ${m.is_tv ? `
                    <div class="toggle-row" style="border-radius:12px;padding:8px 10px;background:rgba(56,189,248,0.08);border:1px solid rgba(125,211,252,0.22);">
                      <div>
                        <div class="toggle-title" style="color:#bae6fd;">🎮 Điều khiển Android TV / Google TV</div>
                        <div class="toggle-sub">Dùng phím mũi tên <strong>↑ ↓ ← →</strong> để di chuyển, <strong>Enter</strong> chọn (OK), <strong>Esc</strong> quay lại. TV dùng ảnh Google chính chủ (không dùng Root / Cài phím cảm ứng).</div>
                      </div>
                    </div>
                    ` : `
                    <div class="toggle-row">
                      <div>
                        <div class="toggle-title">Bật Root (adb root / su)</div>
                        <div class="toggle-sub">${m.api_level === 36 ? 'Root hiện chỉ hỗ trợ Android 14 (chưa hỗ trợ Android 16).' : 'Dùng ảnh Android 14 Google APIs chính chủ · Hỗ trợ app cần quyền Root'}</div>
                      </div>
                      <button data-toggle="root_mode" data-mid="${m.index}" ${(locked || m.api_level === 36) ? 'disabled' : ''} type="button" class="toggle-track ${m.root_mode ? 'is-on' : ''}"><span class="toggle-thumb"></span></button>
                    </div>

                    <div class="toggle-row">
                      <div>
                        <div class="toggle-title">Tự dọn RAM mỗi 30 phút</div>
                        <div class="toggle-sub">${m.eco_mode ? 'Đang tự động kích hoạt theo chế độ Treo game (Eco) · Không tắt game đang mở' : 'Tự xả cache &amp; tiến trình nền định kỳ (chế độ Treo game Eco luôn tự bật tính năng này)'}</div>
                      </div>
                      <button data-toggle="auto_clean_ram" data-mid="${m.index}" ${(m.busy || m.eco_mode) ? 'disabled' : ''} type="button" class="toggle-track ${(m.auto_clean_ram || m.eco_mode) ? 'is-on' : ''}"><span class="toggle-thumb"></span></button>
                    </div>
                    `}

                    <div class="field-block" style="padding-top:8px;border-top:1px solid rgba(255,255,255,0.10);">
                      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
                        <label class="field-label">Proxy riêng cho máy này</label>
                        <span style="font-size:11px;color:${isAlertText(pMsg) ? '#f87171' : '#6ee7b7'};font-weight:600;">${esc(pMsg)}</span>
                      </div>
                      <div class="proxy-row">
                        <select data-field="proxy_mode" data-mid="${m.index}" ${locked ? 'disabled' : ''} class="glass-input">
                          <option value="none" ${m.proxy_mode === 'none' ? 'selected' : ''}>Không dùng</option>
                          <option value="http" ${m.proxy_mode === 'http' ? 'selected' : ''}>HTTP</option>
                          <option value="socks5" ${m.proxy_mode === 'socks5' ? 'selected' : ''}>SOCKS5</option>
                        </select>
                        <input data-field="proxy_address" data-mid="${m.index}" ${locked ? 'disabled' : ''} type="text" value="${esc(m.proxy_address)}" placeholder="host:port hoặc host:port:user:pass" class="glass-input">
                        <button data-act="test_proxy" data-mid="${m.index}" class="glass-pill" style="color:#a5f3fc;padding:6px 11px;">Test IP</button>
                      </div>
                      <p class="field-hint">${locked ? 'Dừng máy ảo này trước khi thay đổi cấu hình, Root hoặc Proxy.' : 'Mỗi máy ảo chạy 1 IP riêng biệt — tự động chặn rò rỉ QUIC Chrome + đồng bộ múi giờ &amp; GPS theo IP Proxy.'}</p>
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
          if (e.target.closest('[data-play]')) return;
          const idx = Number(row.dataset.toggleRow);
          expandedIndex = (expandedIndex === idx) ? null : idx;
          renderList(true);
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
              title: 'Đổi tên máy ảo',
              desc: `Nhập tên mới cho máy "${m.name}":`,
              inputVal: m.name,
              placeholder: 'Tên máy ảo…',
              buttons: [
                { label: 'Hủy', cls: 'glass-pill' },
                {
                  label: 'Lưu tên',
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
              title: `Xóa máy "${m.name}"?`,
              desc: 'Toàn bộ ứng dụng, tài khoản và dữ liệu bên trong máy ảo này sẽ bị xóa vĩnh viễn để giải phóng dung lượng ổ cứng.',
              buttons: [
                { label: 'Hủy', cls: 'glass-pill' },
                {
                  label: 'Xóa vĩnh viễn',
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

    window.addEventListener('pywebviewready', () => {
      refreshState(true);
      setInterval(() => refreshState(false), 1200);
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
            for m in snapshot:
                if self.closing:
                    return
                used = m.disk_usage_bytes()
                with self.lock:
                    self._disk_cache[m.index] = (time.monotonic(), used)
            if self.stop_poll.wait(12.0):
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
                has_userdata = (m.device_dir / 'userdata-qemu.img').is_file()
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
                    'drive_label': drv_label,
                    'drive_free_gb': round(drv_free_gb, 1),
                    'has_userdata': has_userdata,
                    'audio': m.audio,
                    'root_mode': m.root_mode,
                    'auto_clean_ram': m.auto_clean_ram,
                    'eco_mode': m.eco_mode,
                    'shaking': bool(m.shaking),
                    'always_on_top': bool(m.always_on_top),
                    'proxy_mode': m.proxy_mode,
                    'proxy_address': m.proxy_address,
                    'running': m.running,
                    'booted': m.booted,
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
            profile = self.core.PROFILES[m.profile]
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
            if act not in ('rotate', 'screenshot', 'shake', 'ontop') and act not in self.core.QUICK_CONTROL_KEYS:
                return {'ok': False, 'message': 'Thao tác điều khiển không hợp lệ.'}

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
                else:
                    m.send_quick_key(act)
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
        if not target.startswith(('https://vietdroid.com', 'http://vietdroid.com', 'https://www.vietdroid.com', 'https://github.com/svfuns/Vietdroid')):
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
            except Exception:
                pass

    def _poll_one(self, machine):
        if machine.busy or machine.process is None:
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
                if machine.proxy_mode != 'none' and machine.proxy_bridge is not None:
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
                subprocess.Popen(['xdg-open', str(installer.parent)])
                return True
            except OSError:
                return False
        return False

    def shutdown(self):
        self.closing = True
        self.stop_poll.set()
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
    'get_state',
    'import_machine',
    'install_apk',
    'install_update',
    'open_guide',
    'open_keymap_editor',
    'open_log',
    'open_screenshots',
    'open_store',
    'open_url',
    'open_website',
    'pick_create_location',
    'pick_sdk',
    'quick_control',
    'rename_machine',
    'run_banner_action',
    'start_machine',
    'stop_machine',
    'test_proxy',
    'toggle_eco',
    'toggle_keymap',
    'update_machine',
)


def _drive_free_info(path):
    """Return (drive_label, free_gb) for a Windows/POSIX directory safely without raising."""
    try:
        p = Path(path)
        probe = p
        while not probe.exists() and probe.parent != probe:
            probe = probe.parent
        free_gb = shutil.disk_usage(probe).free / (1024 ** 3)
        label = p.drive or str(probe)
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
