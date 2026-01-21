"""
Real Car Classification Model Service
Integrates with cars_cnn_model.pth from team training
"""
import torch
import torch.nn as nn
from torchvision import transforms
from PIL import Image
import os
import logging
from typing import Dict, Tuple, Optional

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Car class labels (4 classes from team's Colab notebook)
CAR_CLASSES = ["Audi", "Swift", "Tata Safari", "Toyota Innova"]


class CarCNNModel(nn.Module):
    """
    CNN Model architecture for car classification
    Architecture: 3 conv layers (16 filters, 5x5 kernel) + 2 FC layers
    Input: 48x48 RGB images
    Output: 4 car classes
    """
    
    def __init__(self, num_classes: int = 4):
        super(CarCNNModel, self).__init__()
        
        # Convolutional layers
        self.conv1 = nn.Conv2d(3, 16, kernel_size=5, padding=2)
        self.bn1 = nn.BatchNorm2d(16)
        
        self.conv2 = nn.Conv2d(16, 16, kernel_size=5, padding=2)
        self.bn2 = nn.BatchNorm2d(16)
        
        self.conv3 = nn.Conv2d(16, 16, kernel_size=5, padding=2)
        self.bn3 = nn.BatchNorm2d(16)
        
        # Pooling, activation, and regularization
        self.pool = nn.MaxPool2d(kernel_size=2, stride=2)
        self.relu = nn.ReLU()
        self.dropout = nn.Dropout(p=0.5)
        
        # Fully connected layers
        # Input size: 48x48 -> 24x24 -> 12x12 -> 6x6 after 3 pooling operations
        # 16 filters * 6 * 6 = 576
        self.fc1 = nn.Linear(16 * 6 * 6, 16)
        self.fc2 = nn.Linear(16, num_classes)
    
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Forward pass through the network"""
        # Conv Block 1: Conv -> BatchNorm -> ReLU -> MaxPool
        x = self.pool(self.relu(self.bn1(self.conv1(x))))
        
        # Conv Block 2: Conv -> BatchNorm -> ReLU -> MaxPool
        x = self.pool(self.relu(self.bn2(self.conv2(x))))
        
        # Conv Block 3: Conv -> BatchNorm -> ReLU -> MaxPool
        x = self.pool(self.relu(self.bn3(self.conv3(x))))
        
        # Flatten for fully connected layers
        x = x.view(x.size(0), -1)
        
        # FC Layer 1: Linear -> ReLU -> Dropout
        x = self.dropout(self.relu(self.fc1(x)))
        
        # FC Layer 2: Linear (output logits)
        x = self.fc2(x)
        
        return x


class RealCarClassifier:
    """
    Car classifier using trained PyTorch model
    Handles model loading, image preprocessing, and prediction
    """
    
    def __init__(self, model_path: str = "cars_cnn_model.pth"):
        """
        Initialize the classifier
        
        Args:
            model_path: Path to the trained model file
        """
        self.model_path = model_path
        self.device = self._get_device()
        self.classes = CAR_CLASSES
        self.num_classes = len(CAR_CLASSES)
        
        # Image preprocessing pipeline
        self.transform = self._create_transform()
        
        # Load model
        self.model = self._load_model()
        
        if self.model:
            logger.info(f"🚗 Model loaded successfully from {model_path}")
            logger.info(f"📱 Using device: {self.device}")
            logger.info(f"🎯 Classes: {', '.join(self.classes)}")
        else:
            logger.warning("⚠️ Model loading failed - predictions may be unavailable")
    
    def _get_device(self) -> torch.device:
        """Determine the best device for inference"""
        if torch.cuda.is_available():
            return torch.device("cuda")
        elif hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
            return torch.device("mps")  # Apple Silicon
        else:
            return torch.device("cpu")
    
    def _create_transform(self) -> transforms.Compose:
        """Create image preprocessing pipeline"""
        return transforms.Compose([
            transforms.Resize((48, 48)),  # Match training input size
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],  # ImageNet normalization
                std=[0.229, 0.224, 0.225]
            )
        ])
    
    def _load_model(self) -> Optional[CarCNNModel]:
        """
        Load the trained model from checkpoint
        
        Returns:
            Loaded model in eval mode, or None if loading fails
        """
        try:
            if not os.path.exists(self.model_path):
                raise FileNotFoundError(f"Model file not found: {self.model_path}")
            
            # Initialize model architecture
            model = CarCNNModel(num_classes=self.num_classes)
            
            # Load checkpoint
            checkpoint = torch.load(
                self.model_path, 
                map_location=self.device,
                weights_only=False
            )
            
            # Extract state dict from different checkpoint formats
            if isinstance(checkpoint, dict):
                if 'model_state_dict' in checkpoint:
                    state_dict = checkpoint['model_state_dict']
                elif 'state_dict' in checkpoint:
                    state_dict = checkpoint['state_dict']
                else:
                    state_dict = checkpoint
            else:
                state_dict = checkpoint
            
            # Load weights
            model.load_state_dict(state_dict)
            
            # Move to device and set to evaluation mode
            model.to(self.device)
            model.eval()
            
            return model
            
        except Exception as e:
            logger.error(f"❌ Error loading model: {str(e)}")
            return None
    
    def _preprocess_image(self, image_path: str) -> torch.Tensor:
        """
        Load and preprocess image for model input
        
        Args:
            image_path: Path to the image file
            
        Returns:
            Preprocessed image tensor
        """
        image = Image.open(image_path).convert('RGB')
        image_tensor = self.transform(image).unsqueeze(0)
        return image_tensor.to(self.device)
    
    def predict(self, image_path: str) -> Dict[str, any]:
        """
        Predict car class from image
        
        Args:
            image_path: Path to the uploaded image file
            
        Returns:
            Dictionary containing:
                - predicted_class: Most likely car class
                - confidence: Confidence score (0-1)
                - all_predictions: All class probabilities sorted by confidence
        """
        if not self.model:
            logger.error("Model not loaded, cannot make prediction")
            raise RuntimeError("Model not available for prediction")
        
        try:
            # Preprocess image
            image_tensor = self._preprocess_image(image_path)
            
            # Make prediction
            with torch.no_grad():
                logits = self.model(image_tensor)
                probabilities = torch.nn.functional.softmax(logits, dim=1)
            
            # Extract results
            probs = probabilities[0].cpu().numpy()
            predicted_idx = int(probs.argmax())
            predicted_class = self.classes[predicted_idx]
            confidence = float(probs[predicted_idx])
            
            # Create predictions dictionary with all classes
            all_predictions = {
                self.classes[i]: float(probs[i]) 
                for i in range(self.num_classes)
            }
            
            # Sort by confidence (descending)
            all_predictions = dict(sorted(
                all_predictions.items(),
                key=lambda item: item[1],
                reverse=True
            ))
            
            logger.info(f"✅ Prediction: {predicted_class} ({confidence:.2%})")
            
            return {
                "predicted_class": predicted_class,
                "confidence": confidence,
                "all_predictions": all_predictions
            }
            
        except Exception as e:
            logger.error(f"❌ Prediction failed: {str(e)}")
            raise RuntimeError(f"Prediction error: {str(e)}")


# Global model instance
_model = None


def get_model() -> RealCarClassifier:
    """Get or create model instance"""
    global _model
    if _model is None:
        _model = RealCarClassifier()
    return _model
