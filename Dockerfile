# SCx61 Capstone - node image (Open MPI 4.1.4 + Python 3.11 + mpi4py + NumPy + Matplotlib + Ray).
FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive

# --- SSH + basic networking/diagnostic tools -----------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
        openssh-server openssh-client python3 \
        iputils-ping iproute2 net-tools procps sudo \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /var/run/sshd

# Non-root user all lab work runs as (Open MPI refuses to run as root).
RUN useradd -m -s /bin/bash student \
    && echo "student ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/student \
    && mkdir -p /home/student/.ssh \
    && chmod 700 /home/student/.ssh

# One shared SSH keypair for the whole cluster, generated at build time.
RUN ssh-keygen -t ed25519 -N "" -f /home/student/.ssh/id_ed25519 -C "scx61-cluster" \
    && cat /home/student/.ssh/id_ed25519.pub >> /home/student/.ssh/authorized_keys \
    && chmod 600 /home/student/.ssh/authorized_keys /home/student/.ssh/id_ed25519 \
    && chmod 644 /home/student/.ssh/id_ed25519.pub \
    && chown -R student:student /home/student/.ssh

# No host-key prompts between cluster nodes.
RUN printf 'Host node0 node1 node2 node3 node4\n\tStrictHostKeyChecking no\n\tUserKnownHostsFile /dev/null\n\tLogLevel ERROR\n' \
    > /home/student/.ssh/config \
    && chmod 600 /home/student/.ssh/config \
    && chown student:student /home/student/.ssh/config

# Same identity for root, so `docker compose exec node0 ssh node1` also works.
RUN mkdir -p /root/.ssh \
    && cp /home/student/.ssh/id_ed25519 /home/student/.ssh/id_ed25519.pub /root/.ssh/ \
    && cp /home/student/.ssh/id_ed25519.pub /root/.ssh/authorized_keys \
    && cp /home/student/.ssh/config /root/.ssh/config \
    && chmod 700 /root/.ssh \
    && chmod 600 /root/.ssh/id_ed25519 /root/.ssh/config /root/.ssh/authorized_keys \
    && chmod 644 /root/.ssh/id_ed25519.pub

RUN ssh-keygen -A

EXPOSE 22

# --- MPI + Python + Ray stack -------------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
        openmpi-bin python3-numpy python3-mpi4py python3-matplotlib python3-pip \
    && rm -rf /var/lib/apt/lists/* \
    && pip3 install --no-cache-dir --break-system-packages ray==2.40.0

# Shared project folder (compose bind-mounts . over it).
RUN mkdir -p /home/student/project \
    && chown student:student /home/student/project

# Support any nodeN hostname (node0..node5+) without host-key prompts.
RUN printf 'Host node*\n\tStrictHostKeyChecking no\n\tUserKnownHostsFile /dev/null\n\tLogLevel ERROR\n' \
    | tee /home/student/.ssh/config /root/.ssh/config >/dev/null \
    && chmod 600 /home/student/.ssh/config /root/.ssh/config \
    && chown student:student /home/student/.ssh/config

COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN sed -i 's/\r$//' /usr/local/bin/entrypoint.sh \
    && chmod +x /usr/local/bin/entrypoint.sh

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["/usr/sbin/sshd", "-D", "-e"]
