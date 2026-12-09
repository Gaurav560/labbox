# Busboard's images, built together: docker buildx bake   (TAG=1.0.1 docker buildx bake to change the tag)
variable "TAG" {
  default = "1.0.0"
}

group "default" {
  targets = ["api", "feed", "web"]
}

target "api" {
  context = "./api"
  args    = { VERSION = TAG }
  tags    = ["localhost:5000/busboard-api:${TAG}"]
}

target "feed" {
  context = "./feed"
  secret  = ["id=feed_token,src=secrets/feed_token.txt"]
  tags    = ["localhost:5000/busboard-feed:${TAG}"]
}

target "web" {
  context = "./web"
  tags    = ["localhost:5000/busboard-web:${TAG}"]
}
