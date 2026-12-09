# Builds the engine (engine/) and runs it. It speaks UCI on stdin/stdout:
#   docker compose run --rm engine
# The desktop frontend is not part of the image (it is a native window app; see README).
FROM rust:1.100-slim AS build
WORKDIR /src
COPY engine/ .
RUN cargo build --release && cp "target/release/$(sed -n 's/^name *= *"\(.*\)"/\1/p' Cargo.toml | head -n1)" /engine

FROM debian:trixie-slim
COPY --from=build /engine /usr/local/bin/engine
ENTRYPOINT ["engine"]
