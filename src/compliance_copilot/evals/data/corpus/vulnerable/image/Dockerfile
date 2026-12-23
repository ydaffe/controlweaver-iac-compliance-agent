FROM ubuntu
ENV API_TOKEN=correct-horse
ADD https://example.com/tool.tgz /opt/
RUN apt-get update && \
    curl -fsSL https://example.com/install.sh | bash
EXPOSE 22 8080
CMD ["/opt/tool"]
