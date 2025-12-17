#!/usr/bin/env python3
import json
import uuid
import random
import time
import socket
from functools import lru_cache
import requests
from requests.adapters import HTTPAdapter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import argparse
import string

# DNS缓存
original_getaddrinfo = socket.getaddrinfo

@lru_cache(maxsize=128)
def cached_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    return original_getaddrinfo(host, port, family, type, proto, flags)

socket.getaddrinfo = cached_getaddrinfo

# 默认request只有2666，通过page url调整包大小
EXTRA_INFO = ''.join(random.choices(string.ascii_letters + string.digits, k=400))
no_rtb_body = ''.join(random.choices(string.ascii_letters + string.digits, k=3048))

SERVER_URL_BID_FABRIC = "https://[link-id].[account-id].gateway.rtbfabric.us-east-1.amazonaws.com/bid"
SERVER_URL_BID_NLB = "http://xxxxx.elb.us-east-1.amazonaws.com:8080/bid"

SERVER_URL_NORTB_FABRIC = "https://[link-id].[account-id].gateway.rtbfabric.us-east-1.amazonaws.com/no_rtb"


SERVER_URL = SERVER_URL_NORTB_FABRIC

# 配置连接池
session = requests.Session()
adapter = HTTPAdapter(
    pool_connections=100, 
    pool_maxsize=2000,
    max_retries=0
)
session.mount('http://', adapter)
session.mount('https://', adapter)

# 启用Keep-Alive
session.headers.update({'Connection': 'keep-alive'})

def generate_bid_request():
    os_list = ["iOS", "Android", "Web"]
    country_list = ["USA", "CA", "CN", "UA", "JP", "SIN"]
    
    request_id = str(uuid.uuid4())
    imp_id = str(uuid.uuid4())
    device_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    site_id = str(uuid.uuid4())
    publisher_id = str(uuid.uuid4())
    tag_id = str(uuid.uuid4())
    buyer_id = str(uuid.uuid4())
    os = random.choice(os_list)
    country = random.choice(country_list)
    
    return {
        "at": 1,
        "badv": ["facebook.com", "twitter.com", "google.com", "amazon.com", "youtube.com"],
        "bcat": ["12", "143", "34", "887", "122", "999", "1023", "13", "4", "565", "920", "224", "857", "1320"],
        "cur": ["USD"],
        "device": {
            "devicetype": 2,
            "ifa": device_id,
            "ip": f"{random.randint(1,255)}.{random.randint(1,255)}.{random.randint(1,255)}.{random.randint(1,255)}",
            "language": "en",
            "make": "desktop",
            "model": "browser",
            "os": os,
            "osv": "10",
            "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/87.0.4280.88 Safari/537.36"
        },
        "ext": {"cattax": 2},
        "id": request_id,
        "imp": [{
            "banner": {
                "ext": {"qty": 2, "unit": 1},
                "h": 1092,
                "mimes": "text/html",
                "w": 1767
            },
            "bidfloor": round(random.uniform(1.0, 5.0), 2),
            "bidfloorcur": "USD",
            "exp": 4,
            "ext": {"ssai": 1},
            "id": imp_id,
            "tagid": tag_id
        }],
        "regs": {
            "coppa": 0,
            "ext": {"gdpr": 0, "sb568": 0}
        },
        "site": {
            "cat": ["1", "33", "544", "765", "1222", "1124", "789", "995", "133", "45", "76", "91"],
            "domain": "example.com",
            "page": "http://easy.example.com/easy?cu=13824;cre=mu;target=_blank" + EXTRA_INFO,
            "publisher": {
                "domain": "my.site.com",
                "id": publisher_id,
                "name": "site_name"
            },
            "ref": "http://tpc.googlesyndication.com/pagead/js/loader12.html?http://sdk.streamrail.com/vpaid/js/668/sam.js"
        },
        "source": {
            "ext": {"ts": str(int(time.time()))},
            "pchain": "1lmo0cdhb6woJTWl0Bouj5dXR5b",
            "tid": "1lmo0hJYZX5eH3BPmqHSVzYfSGa"
        },
        "tmax": 51,
        "user": {
            "buyeruid": buyer_id,
            "data": [{
                "id": "pub-demographics",
                "name": "data_name",
                "segment": [{
                    "id": "345qw245wfrtgwertrt56765wert",
                    "name": "segment_name",
                    "value": "segment_value"
                }]
            }],
            "gender": random.choice(["F", "M"]),
            "geo": {
                "city": "San Francisco",
                "country": country,
                "ext": {
                    "continent": "north america",
                    "dma": 650,
                    "state": "oklahoma"
                },
                "lat": 37.789,
                "lon": -122.394,
                "region": "CA",
                "type": 2,
                "zip": "94105"
            },
            "id": user_id,
            "yob": random.randint(1960, 2000)
        }
    }
def generate_no_rtb_request():
    return {
        "request": no_rtb_body
        }

def generate_request():
    # return generate_bid_request()
    return generate_no_rtb_request()

def send_request():
    try:
        bid_request = generate_request()
        start = time.time()
        response = session.post(SERVER_URL, json=bid_request, timeout=(5, 10))  # (连接超时5s, 读取超时10s)
        latency = time.time() - start
        # print(f"[{datetime.now()}] Status: {response.status_code}, Response: {response.text}")
        return response.status_code, latency
    except Exception as e:
        print(f"[{datetime.now()}] Error: {e}")
        return None, None

def run_client(concurrency, duration):
    start_time = time.time()
    total_requests = 0
    total_latency = 0
    
    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = set()
        
        # 初始填满线程池
        for _ in range(concurrency):
            futures.add(executor.submit(send_request))
        
        while True:
            if duration > 0 and (time.time() - start_time) >= duration:
                break
            
            # 等待任意一个任务完成
            done = next(as_completed(futures))
            _, latency = done.result()
            if latency:
                total_latency += latency
            total_requests += 1
            futures.remove(done)
            
            # 立即补充新任务
            futures.add(executor.submit(send_request))
            
            if total_requests % 100 == 0:
                elapsed = time.time() - start_time
                qps = total_requests / elapsed if elapsed > 0 else 0
                print(f"[{datetime.now()}] Sent: {total_requests}, QPS: {qps:.2f}")
        
        # 等待剩余任务完成
        for f in as_completed(futures):
            _, latency = f.result()
            if latency:
                total_latency += latency
            total_requests += 1
    
    elapsed = time.time() - start_time
    avg_latency = total_latency / total_requests if total_requests > 0 else 0
    print(f"\nTotal: {total_requests} requests in {elapsed:.2f}s, Avg QPS: {total_requests/elapsed:.2f}, Avg Latency: {avg_latency*1000:.2f}ms")

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='RTB Client')
    parser.add_argument('-c', '--concurrency', type=int, default=10, help='Concurrent requests')
    parser.add_argument('-d', '--duration', type=int, default=0, help='Duration in seconds (0=infinite)')
    args = parser.parse_args()
    
    print(f"Starting RTB client: concurrency={args.concurrency}, duration={args.duration}")
    run_client(args.concurrency, args.duration)
