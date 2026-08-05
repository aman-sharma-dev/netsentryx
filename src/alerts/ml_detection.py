import torch
import torch.nn as nn
import torch.optim as optim
import random
import logging
from typing import Dict, Any, Tuple

logger = logging.getLogger("MLAnomalyDetector")

class TrafficAutoencoder(nn.Module):
    def __init__(self, input_dim: int = 6, hidden_dim: int = 4, latent_dim: int = 2):
        super().__init__()
        # Encoder: compresses the 6 input features into a 2D latent space
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.Tanh(),
            nn.Linear(hidden_dim, latent_dim),
            nn.Tanh()
        )
        # Decoder: reconstructs the compressed latent representation back to 6 features
        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, hidden_dim),
            nn.Tanh(),
            nn.Linear(hidden_dim, input_dim)
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        latent = self.encoder(x)
        reconstructed = self.decoder(latent)
        return reconstructed

class SimpleScaler:
    def __init__(self):
        self.means = None
        self.stds = None

    def fit(self, X: torch.Tensor):
        self.means = X.mean(dim=0, keepdim=True)
        self.stds = X.std(dim=0, keepdim=True)
        # Prevent division by zero
        self.stds[self.stds == 0] = 1.0

    def transform(self, X: torch.Tensor) -> torch.Tensor:
        if self.means is None or self.stds is None:
            return X
        return (X - self.means) / self.stds

# Global instances initialized on startup
model: TrafficAutoencoder = None
scaler: SimpleScaler = None
threshold: float = 0.5

def generate_synthetic_normal_data(n_samples: int = 1500) -> torch.Tensor:
    """
    Generates synthetic 'normal' network telemetry data.
    Input vector order:
    [packet_count, byte_count, flow_duration, syn_flag_ratio, port_entropy, byte_rate]
    """
    data = []
    for _ in range(n_samples):
        # Normal traffic has moderate packet/byte volumes
        packet_count = random.uniform(5.0, 50.0)
        byte_count = packet_count * random.uniform(64.0, 800.0)
        flow_duration = random.uniform(2.0, 15.0)
        # Low SYN flag ratio in normal traffic
        syn_flag_ratio = random.uniform(0.0, 0.05)
        # Normal traffic accesses a limited set of ports, giving low entropy
        port_entropy = random.uniform(0.0, 1.2)
        # Byte rate is derived
        byte_rate = byte_count / flow_duration
        
        data.append([
            packet_count,
            byte_count,
            flow_duration,
            syn_flag_ratio,
            port_entropy,
            byte_rate
        ])
    return torch.tensor(data, dtype=torch.float32)

def train_synthetic_model() -> Tuple[TrafficAutoencoder, SimpleScaler, float]:
    """
    Simulates normal traffic, fits the scaler and autoencoder, and calculates the 
    anomaly score threshold dynamically on server startup.
    """
    global model, scaler, threshold
    logger.info("Initializing ML engine auto-training on synthetic data...")

    normal_data = generate_synthetic_normal_data(1500)
    
    # Initialize and fit scaler
    scaler = SimpleScaler()
    scaler.fit(normal_data)
    scaled_data = scaler.transform(normal_data)

    # Initialize model
    model = TrafficAutoencoder()
    optimizer = optim.Adam(model.parameters(), lr=0.01)
    criterion = nn.MSELoss()

    # Train the autoencoder
    model.train()
    epochs = 40
    for epoch in range(epochs):
        optimizer.zero_grad()
        outputs = model(scaled_data)
        loss = criterion(outputs, scaled_data)
        loss.backward()
        optimizer.step()
        if (epoch + 1) % 10 == 0:
            logger.info(f"Auto-training epoch {epoch+1}/{epochs} - Loss: {loss.item():.6f}")

    # Evaluate train reconstruction errors to establish threshold
    model.eval()
    with torch.no_grad():
        reconstructed = model(scaled_data)
        # Element-wise squared error averaged per row
        mse_errors = torch.mean((scaled_data - reconstructed) ** 2, dim=1)
        mean_err = mse_errors.mean().item()
        std_err = mse_errors.std().item()
        # Set dynamic threshold as Mean + 3*StdDev (covers ~99.7% of normal variation)
        threshold = mean_err + 3.0 * std_err

    logger.info(f"Auto-training completed. Established dynamic anomaly threshold: {threshold:.6f}")
    return model, scaler, threshold

def evaluate_telemetry(
    packet_count: float,
    byte_count: float,
    flow_duration: float,
    syn_flag_ratio: float,
    port_entropy: float,
    byte_rate: float
) -> Dict[str, Any]:
    """
    Runs the input features through the trained Autoencoder to evaluate anomaly score.
    Returns:
        Dict detailing classification, score, threshold, and threat level.
    """
    global model, scaler, threshold
    if model is None or scaler is None:
        raise ValueError("ML PyTorch model or scaler has not been initialized.")

    input_vector = torch.tensor([[
        packet_count,
        byte_count,
        flow_duration,
        syn_flag_ratio,
        port_entropy,
        byte_rate
    ]], dtype=torch.float32)

    model.eval()
    with torch.no_grad():
        scaled_vector = scaler.transform(input_vector)
        reconstructed = model(scaled_vector)
        mse_loss = torch.mean((scaled_vector - reconstructed) ** 2, dim=1).item()

    is_anomaly = mse_loss > threshold
    
    # Assess Threat level based on multiplier of threshold exceeded
    if is_anomaly:
        if mse_loss > threshold * 4.0:
            threat_level = "critical"
        elif mse_loss > threshold * 2.0:
            threat_level = "high"
        else:
            threat_level = "medium"
    else:
        threat_level = "low"

    return {
        "anomaly": is_anomaly,
        "anomaly_score": mse_loss,
        "threshold": threshold,
        "threat_level": threat_level
    }
