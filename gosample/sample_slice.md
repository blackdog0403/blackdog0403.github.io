---
# Go Tour exercise kept as plain Markdown, as originally published.
layout: page
title: "Go Tour: Slices (Pic)"
---
package main

import "code.google.com/p/go-tour/pic"

func Pic(dx, dy int) [][]uint8 {

    p := make([][]uint8, dy)

    for i := range p {
		p[i] = make([]uint8, dx)
	}

	for y, row := range p {
		for x := range row {
			row[x] = uint8(x * y)
		}
	}

	return p
}

func main() {
    pic.Show(Pic)
}
