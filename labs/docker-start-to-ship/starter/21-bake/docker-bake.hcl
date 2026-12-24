# Busboard's images, built together: docker buildx bake   (TAG=1.0.1 docker buildx bake to change the tag)
variable "TAG" {
  default = "1.0.0"
}

# TODO (task bake_targets): one command builds api, feed and web, each from its folder and tagged localhost:5000/busboard-NAME
#   with TAG. The API's build argument VERSION is TAG, too. The feed needs its secret, feed_token.
