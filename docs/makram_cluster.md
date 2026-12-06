Docker 3-Node MPI Cluster & Networking (compose.yaml, Dockerfile, hostfile)

Author: Makram
Role: Containerized Multi-Node Cluster, Passwordless SSH & Shared Storage

1. Cluster Topology (config/compose.yaml)
Runs 3 Debian Bookworm containers (node0, node1, node2) connected over a user-defined bridge network (clusternet) with embedded Docker DNS.
Uses ssh-keyscan healthchecks and depends_on: condition: service_healthy so worker nodes wait until node0 is ready.
Bind-mounts ../work -> /home/student/work and ../results -> /home/student/results across all 3 containers.
2. Container Image (source_code/Dockerfile & entrypoint.sh)
Installs Open MPI 4.1.4 (openmpi-bin), Python 3, python3-mpi4py, python3-numpy, and python3-matplotlib.
Creates a non-root user student (required by mpirun) with a shared Ed25519 SSH keypair for passwordless node-to-node communication.
3. Process Placement (work/hostfile)
text
node0 slots=2
node1 slots=2
node2 slots=2
Verified cluster connectivity with mpirun --hostfile hostfile -n 6 hostname, confirming 2 MPI processes per node.
