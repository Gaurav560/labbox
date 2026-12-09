#!/bin/sh
# Chapter 12 setup: remove chapter 11's hog and its namespace, to give their memory back.
kubectl delete namespace ch11 --ignore-not-found --wait=false >/dev/null
echo "Removed the namespace ch11."
