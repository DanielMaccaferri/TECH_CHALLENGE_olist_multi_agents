FROM tomcat:10.1-jdk21-temurin

RUN rm -rf /usr/local/tomcat/webapps/*

COPY tomcat/server.xml /usr/local/tomcat/conf/server.xml
COPY olist_report.html /usr/local/tomcat/webapps/ROOT/index.html

EXPOSE 10000
