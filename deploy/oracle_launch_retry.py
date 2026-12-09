"""Keeps asking Oracle for the free Arm server until it has one (runs on the owner's laptop).

Oracle's free Arm servers (VM.Standard.A1.Flex) are often 'Out of host capacity' in a region; capacity frees up
at random moments, so the only way in is to ask again every minute or so. Cloud Shell closes after 60 minutes
without typing, so this runs locally with an Oracle API key (~/.oci/config, key file ~/.oci/oci_api_key.pem).

    python deploy/oracle_launch_retry.py            (or pythonw, hidden)
    python deploy/oracle_launch_retry.py --micro    the small free AMD server instead (VM.Standard.E2.1.Micro,
                                                    1 GB; the free tier allows two, n8n-host uses one)

- Stops as soon as an instance called psx-pipeline exists (created by this script or by hand).
- When it is created: waits until it runs and writes the public IP to ~/.oci/psx_server.txt.
- Log: ~/.oci/psx_launch.log (one line per try). Safe to stop and start again at any time.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import oci

NAME = "psx-pipeline"
MICRO = "--micro" in sys.argv
SHAPE = "VM.Standard.E2.1.Micro" if MICRO else "VM.Standard.A1.Flex"
OCPUS, MEMORY = (1, 1) if MICRO else (1, 6)   # a micro is a fixed shape: no shape_config is sent
HOME = Path.home()
LOG = HOME / ".oci" / "psx_launch.log"
DONE = HOME / ".oci" / "psx_server.txt"
SSH_PUB = HOME / ".ssh" / "psx_oracle.pub"
WAIT, BUSY_WAIT, DAYS = 120, 240, 14  # 60 s drew 'too many requests' every other try


def log(msg: str) -> None:
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + msg
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def existing(cc, comp):
    for i in cc.list_instances(comp, display_name=NAME, retry_strategy=oci.retry.NoneRetryStrategy()).data:
        if i.lifecycle_state not in ("TERMINATED", "TERMINATING"):
            return i
    return None


def public_ip(cfg, comp, inst_id):
    cc = oci.core.ComputeClient(cfg)
    net = oci.core.VirtualNetworkClient(cfg)
    for _ in range(60):
        inst = cc.get_instance(inst_id).data
        if inst.lifecycle_state == "RUNNING":
            for va in cc.list_vnic_attachments(comp, instance_id=inst_id).data:
                ip = net.get_vnic(va.vnic_id).data.public_ip
                if ip:
                    return ip
        time.sleep(15)
    return None


def main() -> None:
    cfg = oci.config.from_file()
    comp = cfg["tenancy"]
    idn = oci.identity.IdentityClient(cfg)
    cc = oci.core.ComputeClient(cfg)
    net = oci.core.VirtualNetworkClient(cfg)
    ad = idn.list_availability_domains(comp).data[0].name
    sub = next(s.id for s in net.list_subnets(comp).data if not s.prohibit_public_ip_on_vnic)
    ssh = SSH_PUB.read_text().strip()
    log(f"start: pid {os.getpid()}, {SHAPE} {OCPUS} OCPU / {MEMORY} GB in {ad}")
    img, img_at, tries, end = None, 0.0, 0, time.time() + DAYS * 86400
    while time.time() < end:
        try:
            inst = existing(cc, comp)
            if inst is not None:
                log(f"instance exists ({inst.lifecycle_state}); waiting for its public IP")
                ip = public_ip(cfg, comp, inst.id)
                DONE.write_text(f"name={NAME}\nip={ip}\nid={inst.id}\n", encoding="utf-8")
                log(f"DONE: {NAME} public IP {ip}")
                return
            if img is None or time.time() - img_at > 86400:
                imgs = cc.list_images(comp, operating_system="Canonical Ubuntu", operating_system_version="24.04",
                                      shape=SHAPE, sort_by="TIMECREATED", sort_order="DESC").data
                img, img_at = imgs[0].id, time.time()
            tries += 1
            details = oci.core.models.LaunchInstanceDetails(
                compartment_id=comp, availability_domain=ad, display_name=NAME, shape=SHAPE,
                shape_config=None if MICRO else oci.core.models.LaunchInstanceShapeConfigDetails(ocpus=OCPUS, memory_in_gbs=MEMORY),
                source_details=oci.core.models.InstanceSourceViaImageDetails(image_id=img),
                create_vnic_details=oci.core.models.CreateVnicDetails(subnet_id=sub, assign_public_ip=True),
                metadata={"ssh_authorized_keys": ssh})
            r = cc.launch_instance(details, retry_strategy=oci.retry.NoneRetryStrategy()).data
            log(f"try {tries}: CREATED ({r.lifecycle_state})")
            continue  # next round finds it and records the IP
        except oci.exceptions.ServiceError as e:
            log(f"try {tries}: {e.status} {e.code} {str(e.message)[:80]}")
            time.sleep(BUSY_WAIT if e.status == 429 else WAIT)
        except Exception as e:  # noqa: BLE001  network blip, laptop waking from sleep
            log(f"try {tries}: {type(e).__name__} {str(e)[:80]}")
            time.sleep(WAIT)
    log("gave up after the time limit")


if __name__ == "__main__":
    main()
