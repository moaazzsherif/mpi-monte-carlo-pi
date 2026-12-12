Docker 6-Node MPI Cluster & Networking (docker-compose.yml, Dockerfile, hostfile)

Author: Makram
Role: Containerized Multi-Node Cluster, Passwordless SSH & Shared Storage

1. Cluster Topology (docker-compose.yml)
Runs 6 Debian Bookworm containers (node0, node1, node2, node3, node4, node5) connected over a user-defined bridge network (clusternet) with embedded Docker DNS.
Uses ssh-keyscan healthchecks and depends_on: condition: service_healthy so worker nodes wait until node0 is ready.
Bind-mounts . -> /home/student/project across all 6 containers.
2. Container Image (Dockerfile & entrypoint.sh)
Installs Open MPI 4.1.4 (openmpi-bin), Python 3, python3-mpi4py, python3-numpy, python3-matplotlib, and Ray 2.40.0.
Creates a non-root user student (required by mpirun) with a shared Ed25519 SSH keypair and Host node* SSH config for passwordless node-to-node communication.
3. Process Placement (src/distributed/hostfile)
node0 slots=2
node1 slots=2
node2 slots=2
node3 slots=2
node4 slots=2
node5 slots=2
Verified cluster connectivity with `mpirun --hostfile src/distributed/hostfile -n 6 --map-by node hostname` (1 rank per node across node0..node5) and `-n 12 hostname` (all 12 slots).
