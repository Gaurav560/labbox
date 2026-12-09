# Busboard's images, built together: docker buildx bake   (TAG=1.0.1 docker buildx bake to change the tag)
variable "TAG" {
  default = "1.0.0"
}

# TODO (task bake_targets): a group default with the targets api, feed and web; each target with its context
#   (./api, ./feed, ./web) and the tag localhost:5000/busboard-NAME:${TAG}. The feed needs the secret
#   id=feed_token,src=secrets/feed_token.txt.
