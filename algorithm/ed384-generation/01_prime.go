// Generate the field. Public-data arithmetic only.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"math/big"
	"os"
)

func main() {
	path := flag.String("json", "params.json", "output JSON (replaced with step1 only)")
	flag.Parse()
	configData, err := os.ReadFile("config.json")
	if err != nil {
		panic(err)
	}
	var config struct {
		Bits uint `json:"bits"`
	}
	if err := json.Unmarshal(configData, &config); err != nil {
		panic(err)
	}
	if config.Bits < 3 {
		panic("config.json: bits must be at least 3")
	}
	// Match Ed25519: p = 5 mod 8, i.e. c = 3 mod 8.
	twoBits := new(big.Int).Lsh(big.NewInt(1), config.Bits)
	p := new(big.Int)
	c := big.NewInt(3)
	tested := 0
	for ; ; c.Add(c, big.NewInt(8)) {
		p.Sub(twoBits, c)
		tested++
		if uint(p.BitLen()) != config.Bits {
			panic(fmt.Sprintf("no %d-bit prime found", config.Bits))
		}
		if p.ProbablyPrime(64) {
			break
		}
	}
	diff := new(big.Int).Sub(twoBits, p)
	doc := map[string]any{
		"step1": map[string]any{
			"field": map[string]any{
				"bits":    config.Bits,
				"p":       p.String(),
				"p_hex":   fmt.Sprintf("0x%x", p),
				"p_expr":  fmt.Sprintf("2^%d-%d", config.Bits, diff),
				"c":       c.String(),
				"p_mod_8": 5,
			},
		},
	}
	data, err := json.MarshalIndent(doc, "", "  ")
	if err != nil {
		panic(err)
	}
	f, err := os.OpenFile(*path, os.O_WRONLY|os.O_CREATE|os.O_TRUNC, 0644)
	if err != nil {
		panic(err)
	}
	if _, err = f.Write(append(data, '\n')); err != nil {
		f.Close()
		panic(err)
	}
	if err = f.Close(); err != nil {
		panic(err)
	}
	fmt.Printf("p = %s\nc = %s; tested %d candidates\n", p, c, tested)
}
