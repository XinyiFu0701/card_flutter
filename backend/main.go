package main

import (
	"database/sql"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"math"
	"net/http"
	"os"
	"path/filepath"
	"sort"
	"strings"

	"github.com/gin-contrib/cors"
	"github.com/gin-gonic/gin"
	_ "github.com/go-sql-driver/mysql"
)

type Card struct {
	ID        int       `json:"id"`
	Name      string    `json:"name"`
	SetName   string    `json:"set_name"`
	Number    string    `json:"number"`
	Rarity    string    `json:"rarity"`
	ImageURL  string    `json:"image_url"`
	Price     float64   `json:"price"`
	Embedding []float64 `json:"-"`
}

type MatchResult struct {
	Card       Card    `json:"card"`
	Similarity float64 `json:"similarity"`
}

var (
	db    *sql.DB
	cards []Card
)

func main() {
	dsn := getEnv("MYSQL_DSN", "root:@tcp(127.0.0.1:3306)/erent?charset=utf8mb4&parseTime=True")
	var err error
	db, err = sql.Open("mysql", dsn)
	if err != nil {
		log.Fatalf("Failed to connect to MySQL: %v", err)
	}
	defer db.Close()

	if err := db.Ping(); err != nil {
		log.Fatalf("MySQL ping failed: %v", err)
	}
	log.Println("Connected to MySQL")

	initDB()
	loadCards()

	r := gin.Default()
	r.Use(cors.Default())

	r.Static("/card_images", "./card_images")

	api := r.Group("/api")
	{
		api.POST("/recognize", handleRecognize)
		api.GET("/cards", handleListCards)
	}

	port := getEnv("PORT", "8000")
	log.Printf("Server starting on :%s", port)
	r.Run(":" + port)
}

func initDB() {
	query := `CREATE TABLE IF NOT EXISTS cards (
		id INT AUTO_INCREMENT PRIMARY KEY,
		name VARCHAR(255) NOT NULL,
		set_name VARCHAR(255) DEFAULT '',
		number VARCHAR(50) DEFAULT '',
		rarity VARCHAR(100) DEFAULT '',
		image_url VARCHAR(500) DEFAULT '',
		price DOUBLE DEFAULT 0,
		embedding JSON DEFAULT NULL
	) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;`

	if _, err := db.Exec(query); err != nil {
		log.Fatalf("Failed to create table: %v", err)
	}
	log.Println("Table 'cards' ready")
}

func loadCards() {
	rows, err := db.Query("SELECT id, name, set_name, number, rarity, image_url, price, embedding FROM cards")
	if err != nil {
		log.Fatalf("Failed to load cards: %v", err)
	}
	defer rows.Close()

	cards = nil
	for rows.Next() {
		var c Card
		var embJSON sql.NullString
		if err := rows.Scan(&c.ID, &c.Name, &c.SetName, &c.Number, &c.Rarity, &c.ImageURL, &c.Price, &embJSON); err != nil {
			log.Printf("Scan error: %v", err)
			continue
		}
		if embJSON.Valid && embJSON.String != "" {
			json.Unmarshal([]byte(embJSON.String), &c.Embedding)
		}
		cards = append(cards, c)
	}
	log.Printf("Loaded %d cards from database", len(cards))
}

func handleRecognize(c *gin.Context) {
	file, header, err := c.Request.FormFile("image")
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "No image uploaded"})
		return
	}
	defer file.Close()

	tmpDir := os.TempDir()
	tmpFile := filepath.Join(tmpDir, "upload_"+header.Filename)
	out, err := os.Create(tmpFile)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "Failed to save uploaded file"})
		return
	}
	io.Copy(out, file)
	out.Close()
	defer os.Remove(tmpFile)

	embedding, err := getEmbedding(tmpFile)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("Embedding extraction failed: %v", err)})
		return
	}

	results := findMatches(embedding, 5)
	c.JSON(http.StatusOK, gin.H{
		"matches": results,
		"count":   len(results),
	})
}

func handleListCards(c *gin.Context) {
	type cardInfo struct {
		ID       int     `json:"id"`
		Name     string  `json:"name"`
		SetName  string  `json:"set_name"`
		Number   string  `json:"number"`
		Rarity   string  `json:"rarity"`
		ImageURL string  `json:"image_url"`
		Price    float64 `json:"price"`
	}
	var result []cardInfo
	for _, card := range cards {
		result = append(result, cardInfo{
			ID: card.ID, Name: card.Name, SetName: card.SetName,
			Number: card.Number, Rarity: card.Rarity, ImageURL: card.ImageURL,
			Price: card.Price,
		})
	}
	c.JSON(http.StatusOK, gin.H{"cards": result, "count": len(result)})
}

func getEmbedding(imagePath string) ([]float64, error) {
	pythonScript := filepath.Join(".", "extract_embedding.py")
	if _, err := os.Stat(pythonScript); os.IsNotExist(err) {
		return nil, fmt.Errorf("extract_embedding.py not found")
	}

	python := getEnv("PYTHON_BIN", "python3.11")
	cmd := fmt.Sprintf("%s %s %s", python, pythonScript, imagePath)
	out, err := runCommand(cmd)
	if err != nil {
		return nil, fmt.Errorf("python script error: %v, output: %s", err, out)
	}

	var embedding []float64
	if err := json.Unmarshal([]byte(strings.TrimSpace(out)), &embedding); err != nil {
		return nil, fmt.Errorf("failed to parse embedding: %v", err)
	}
	return embedding, nil
}

func runCommand(cmd string) (string, error) {
	out, err := execCommand("bash", "-c", cmd)
	return out, err
}

func execCommand(name string, args ...string) (string, error) {
	c := &commandRunner{}
	return c.run(name, args...)
}

type commandRunner struct{}

func (cr *commandRunner) run(name string, args ...string) (string, error) {
	cmd := newOSCommand(name, args...)
	out, err := cmd.CombinedOutput()
	return string(out), err
}

func findMatches(query []float64, topK int) []MatchResult {
	var results []MatchResult
	for _, card := range cards {
		if len(card.Embedding) == 0 {
			continue
		}
		sim := cosineSimilarity(query, card.Embedding)
		results = append(results, MatchResult{Card: card, Similarity: sim})
	}

	sort.Slice(results, func(i, j int) bool {
		return results[i].Similarity > results[j].Similarity
	})

	if len(results) > topK {
		results = results[:topK]
	}

	filtered := make([]MatchResult, 0)
	for _, r := range results {
		if r.Similarity > 0.5 {
			filtered = append(filtered, r)
		}
	}
	return filtered
}

func cosineSimilarity(a, b []float64) float64 {
	if len(a) != len(b) || len(a) == 0 {
		return 0
	}
	var dot, normA, normB float64
	for i := range a {
		dot += a[i] * b[i]
		normA += a[i] * a[i]
		normB += b[i] * b[i]
	}
	if normA == 0 || normB == 0 {
		return 0
	}
	return dot / (math.Sqrt(normA) * math.Sqrt(normB))
}

func getEnv(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}
