from scapy.all import Ether, IP, UDP, Raw, sendp, get_if_hwaddr, conf
import sys
import time

# ========== 修正配置（匹配当前网卡和 3.txt 参数）==========
# 使用当前网卡的真实 MAC（诊断显示为 a8:2b:dd:2c:33:ee）
SRC_MAC = "a8:2b:dd:2c:33:ee"        # ← 修正：使用真实MAC，不伪造QLogic
DST_MAC = "08:11:02:03:04:06"        # 目的MAC（写死，与3.txt一致）

# IP 必须与 3.txt 一致（当前诊断显示为.88，需改为.66）
SRC_IP  = "172.24.8.66"              # ← 修正：匹配3.txt的源IP
DST_IP  = "232.64.2.12"              # 组播目的IP（与3.txt一致）

SRC_PORT = 10000                     # 与3.txt一致
DST_PORT = 20035
PAYLOAD_SIZE = 1458                  # 与3.txt的Len=1458一致

# GUID 正确（诊断已确认）
IFACE = r"\Device\NPF_{029A4F61-2946-4C70-A25A-78EC878D4933}"  # Realtek PCIe GbE, MAC=a8:2b:dd:2c:33:ee

# 发送控制
TOTAL_PACKETS = 100000
TARGET_MBPS = 10
PACKET_BITS = 1500 * 8               # 1500字节帧（与3.txt一致）
PPS = TARGET_MBPS * 1000000 / PACKET_BITS
INTERVAL = 1.0 / PPS

print("[+] 配置验证（模仿 3.txt 成功案例）：")
print(f"    本机MAC: {SRC_MAC} (LCFCElectron)")
print(f"    目的MAC: {DST_MAC}")
print(f"    源IP:    {SRC_IP} (必须与3.txt一致)")
print(f"    目的IP:  {DST_IP}")
print(f"    网卡GUID: {IFACE}")

# 验证
try:
    actual_mac = get_if_hwaddr(IFACE)
    print(f"[+] 网卡实际MAC: {actual_mac}")
    if actual_mac.lower() != SRC_MAC.lower():
        print(f"[!] 警告：配置MAC与真实MAC不一致！")
        print(f"    如果设备B有MAC过滤，必须使用真实MAC: {actual_mac}")
        # 自动修正为真实MAC
        SRC_MAC = actual_mac
        print(f"    已自动修正 SRC_MAC 为: {SRC_MAC}")
except Exception as e:
    print(f"[-] 网卡错误: {e}")
    sys.exit(1)

# 检查IP是否为172.24.8.66
print(f"\n[!] 重要：请确认本机IP已设置为 172.24.8.66")
print(f"    当前诊断显示IP为 172.24.8.88，请运行：")
print(f"    netsh interface ip set address '以太网' static 172.24.8.66 255.255.0.0")

# 构造数据（00-FF循环，1458字节）
payload = bytes([i % 256 for i in range(PAYLOAD_SIZE)])

# 组装包（与3.txt一致：1500字节总长度，TTL=64）
packet = Ether(src=SRC_MAC, dst=DST_MAC, type=0x0800) / \
         IP(src=SRC_IP, dst=DST_IP, ttl=64, flags=0) / \
         UDP(sport=SRC_PORT, dport=DST_PORT) / \
         Raw(load=payload)

# 强制计算校验和（防止网卡offload）
packet = packet.__class__(bytes(packet))

print(f"\n[+] 包构造完成：{len(packet)} 字节")
print(f"[+] IP校验和: 0x{packet[IP].chksum:04X}, UDP校验和: 0x{packet[UDP].chksum:04X}")

# 发送
sent_count = 0
start_time = time.perf_counter()
next_send_time = start_time

print(f"\n[*] 开始发送 {TOTAL_PACKETS} 包 @ {TARGET_MBPS}Mbps...")

try:
    for i in range(TOTAL_PACKETS):
        while time.perf_counter() < next_send_time:
            pass
        
        sendp(packet, iface=IFACE, verbose=False)
        sent_count += 1
        next_send_time += INTERVAL
        
        if sent_count % 10000 == 0:
            elapsed = time.perf_counter() - start_time
            print(f"[{elapsed:6.1f}s] 已发送 {sent_count} 包")

except KeyboardInterrupt:
    print(f"\n[!] 用户中断")

elapsed = time.perf_counter() - start_time
print(f"\n[+] 完成: {sent_count} 包, {elapsed:.2f}s, {sent_count*PACKET_BITS/elapsed/1000000:.1f} Mbps")