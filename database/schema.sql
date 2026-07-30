-- schema.sql
-- Career Compass database schema (MySQL / MariaDB)
-- Target database: career_compass

CREATE TABLE IF NOT EXISTS Users (
    user_id           INT AUTO_INCREMENT PRIMARY KEY,
    name              VARCHAR(100) NOT NULL,
    email             VARCHAR(150) NOT NULL UNIQUE,
    phone             VARCHAR(20) NOT NULL,
    age               INT NOT NULL,
    gender            VARCHAR(20),
    education         VARCHAR(100),
    degree            VARCHAR(100),
    college           VARCHAR(150),
    graduation_year   INT,
    experience        DECIMAL(5,2) DEFAULT 0,
    preferred_industry VARCHAR(100),
    career_goal       VARCHAR(150),
    location          VARCHAR(100),
    password_hash     VARCHAR(255) NOT NULL,
    created_at        VARCHAR(40) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS UserSkills (
    skill_id   INT AUTO_INCREMENT PRIMARY KEY,
    user_id    INT NOT NULL,
    skill_name VARCHAR(100) NOT NULL,
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS UserInterests (
    interest_id   INT AUTO_INCREMENT PRIMARY KEY,
    user_id       INT NOT NULL,
    interest_name VARCHAR(100) NOT NULL,
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS Careers (
    career_id            INT AUTO_INCREMENT PRIMARY KEY,
    name                 VARCHAR(150) NOT NULL UNIQUE,
    category             VARCHAR(100),
    description          TEXT,
    education_required   VARCHAR(100),
    experience_required  DECIMAL(5,2) DEFAULT 0,
    average_salary       DECIMAL(12,2) DEFAULT 0,
    difficulty           VARCHAR(50),
    future_demand        VARCHAR(50)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS CareerSkills (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    career_id  INT NOT NULL,
    skill_name VARCHAR(100) NOT NULL,
    FOREIGN KEY (career_id) REFERENCES Careers(career_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS CareerInterests (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    career_id     INT NOT NULL,
    interest_name VARCHAR(100) NOT NULL,
    FOREIGN KEY (career_id) REFERENCES Careers(career_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS Recommendations (
    recommendation_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id           INT NOT NULL,
    career_id         INT NOT NULL,
    compatibility     DECIMAL(6,3) NOT NULL,
    generated_at      VARCHAR(40) NOT NULL,
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (career_id) REFERENCES Careers(career_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS Roadmaps (
    roadmap_id  INT AUTO_INCREMENT PRIMARY KEY,
    career_id   INT NOT NULL,
    stage_name  VARCHAR(150) NOT NULL,
    stage_order INT NOT NULL,
    topics      TEXT NOT NULL,   -- JSON-encoded list of topics
    FOREIGN KEY (career_id) REFERENCES Careers(career_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS Reports (
    report_id   INT AUTO_INCREMENT PRIMARY KEY,
    user_id     INT NOT NULL,
    file_path   VARCHAR(255) NOT NULL,
    format      VARCHAR(20) NOT NULL,
    created_at  VARCHAR(40) NOT NULL,
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE INDEX idx_userskills_user ON UserSkills(user_id);
CREATE INDEX idx_userinterests_user ON UserInterests(user_id);
CREATE INDEX idx_careerskills_career ON CareerSkills(career_id);
CREATE INDEX idx_careerinterests_career ON CareerInterests(career_id);
CREATE INDEX idx_recommendations_user ON Recommendations(user_id);
