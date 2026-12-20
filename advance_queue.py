#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""推进待处理队列: 消费 pending.txt 头部 N 个 code, 剩余部分写回。

由 collect job 调用, 保证下一次 push 触发的新一轮能接着跑, 形成自持链路。
用法: python3 advance_queue.py <N>
"""
import os
import sys

PENDING = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pending.txt')

n = int(sys.argv[1]) if len(sys.argv) > 1 else 0
if not os.path.exists(PENDING):
    print('[queue] pending.txt 不存在, 跳过')
    sys.exit(0)

with open(PENDING, encoding='utf-8') as f:
    lines = [l.strip() for l in f if l.strip()]

if n <= 0:
    print(f'[queue] N={n}, 队列不动 (剩余 {len(lines)})')
    sys.exit(0)

rest = lines[n:]
with open(PENDING, 'w', encoding='utf-8') as f:
    if rest:
        f.write('\n'.join(rest) + '\n')
print(f'[queue] 消耗 {n} 个, 队列剩余 {len(rest)}')
if not rest:
    print('[queue] 队列已清空, 全量处理完成')
