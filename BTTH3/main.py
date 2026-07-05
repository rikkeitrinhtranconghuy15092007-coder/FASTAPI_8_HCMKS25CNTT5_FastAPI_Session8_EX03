from datetime import datetime
from typing import Optional
from fastapi import FastAPI, HTTPException, Path, Query, status, Response
from pydantic import BaseModel

app = FastAPI()

# ==========================================
# 1. DỮ LIỆU GIẢ LẬP BAN ĐẦU
# ==========================================
desks = [
    {"id": 1, "desk_number": "DSK-A-01", "zone": "Zone A - Quiet Space", "price_per_day": 150000.0, "status": "AVAILABLE"},
    {"id": 2, "desk_number": "DSK-B-02", "zone": "Zone B - Creative", "price_per_day": 200000.0, "status": "AVAILABLE"},
    {"id": 3, "desk_number": "DSK-C-03", "zone": "Zone C - Panoramic", "price_per_day": 250000.0, "status": "MAINTENANCE"}
]

bookings = [
    {
        "id": 1,
        "desk_id": 1,
        "customer_name": "Nguyen Van A",
        "booking_date": "2026-07-01",
        "payment_status": "PAID"
    }
]

# Khuôn mẫu nhận dữ liệu gửi lên từ Frontend
class DeskInput(BaseModel):
    desk_number: str
    zone: str
    price_per_day: float
    status: str

class BookingInput(BaseModel):
    desk_id: int
    customer_name: str
    booking_date: str
    payment_status: str


# ==========================================
# 2. CÁC API QUẢN LÝ BÀN LÀM VIỆC (DESKS)
# ==========================================

# Thêm bàn làm việc mới
@app.post("/desks", status_code=201)
def create_desk(data: DeskInput):
    if data.price_per_day <= 0:
        raise HTTPException(status_code=400, detail="Giá thuê mỗi ngày phải lớn hơn 0.")
    if data.status not in ["AVAILABLE", "UNAVAILABLE", "MAINTENANCE"]:
        raise HTTPException(status_code=400, detail="Trạng thái bàn không đúng quy chuẩn.")
    
    # Kiểm tra trùng desk_number
    for d in desks:
        if d["desk_number"].upper() == data.desk_number.upper():
            raise HTTPException(status_code=400, detail="Mã số bàn này đã tồn tại.")

    new_desk = {
        "id": max([d["id"] for d in desks], default=0) + 1,
        "desk_number": data.desk_number.upper(),
        "zone": data.zone,
        "price_per_day": data.price_per_day,
        "status": data.status
    }
    desks.append(new_desk)
    return new_desk

# Lấy danh sách bàn làm việc + Tìm kiếm và Bộ lọc
@app.get("/desks")
def get_desks(zone_keyword: Optional[str] = None, max_price: Optional[float] = None, status: Optional[str] = None):
    results = desks.copy()
    if zone_keyword:
        results = [d for d in results if zone_keyword.lower() in d["zone"].lower()]
    if max_price is not None:
        results = [d for d in results if d["price_per_day"] <= max_price]
    if status:
        results = [d for d in results if d["status"] == status]
    return results

# Lấy thông tin chi tiết một bàn làm việc
@app.get("/desks/{desk_id}")
def get_desk_detail(desk_id: int):
    for d in desks:
        if d["id"] == desk_id:
            return d
    raise HTTPException(status_code=404, detail="Desk not found")

# Cập nhật thông tin bàn làm việc (Giữ nguyên ID)
@app.put("/desks/{desk_id}")
def update_desk(desk_id: int, data: DeskInput):
    for d in desks:
        if d["id"] == desk_id:
            if data.price_per_day <= 0:
                raise HTTPException(status_code=400, detail="Giá thuê phải lớn hơn 0.")
            if data.status not in ["AVAILABLE", "UNAVAILABLE", "MAINTENANCE"]:
                raise HTTPException(status_code=400, detail="Trạng thái không hợp lệ.")
            
            # Kiểm tra trùng số bàn với các bàn khác
            for other in desks:
                if other["id"] != desk_id and other["desk_number"].upper() == data.desk_number.upper():
                    raise HTTPException(status_code=400, detail="Mã số bàn đã bị trùng với vị trí khác.")
            
            d["desk_number"] = data.desk_number.upper()
            d["zone"] = data.zone
            d["price_per_day"] = data.price_per_day
            d["status"] = data.status
            return d
    raise HTTPException(status_code=404, detail="Desk not found")

# Xóa bàn làm việc khỏi hệ thống (Trả về 204 No Content, không kèm Body)
@app.delete("/desks/{desk_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_desk(desk_id: int):
    for d in desks:
        if d["id"] == desk_id:
            desks.remove(d)
            return Response(status_code=status.HTTP_204_NO_CONTENT)
    raise HTTPException(status_code=404, detail="Desk not found")


# ==========================================
# 3. API ĐẶT CHỖ VĂN PHÒNG (BOOKINGS)
# ==========================================

# Đăng ký đặt chỗ bàn làm việc
@app.post("/bookings", status_code=201)
def create_booking(data: BookingInput):
    if data.payment_status not in ["PENDING", "PAID", "CANCELLED"]:
        raise HTTPException(status_code=400, detail="Trạng thái thanh toán phải là: PENDING, PAID, CANCELLED.")

    # Bước 1: Kiểm tra desk_id có tồn tại không
    desk = None
    for d in desks:
        if d["id"] == data.desk_id:
            desk = d
            break

    if not desk:
        raise HTTPException(status_code=404, detail="Bàn làm việc được chọn không tồn tại.")
    
    # Bước 2: Kiểm tra bàn làm việc có sẵn sàng không (AVAILABLE)
    if desk["status"] != "AVAILABLE":
        raise HTTPException(status_code=400, detail=f"Bàn làm việc hiện không sẵn sàng phục vụ (Trạng thái: {desk['status']}).")

    # Bước 3: Kiểm tra trùng lịch (Overbooking)
    for b in bookings:
        if b["desk_id"] == data.desk_id and b["booking_date"] == data.booking_date:
            raise HTTPException(status_code=400, detail="Vị trí bàn này đã có người đặt trước trong ngày đã chọn.")

    # Sinh mã định danh tự tăng max(id) + 1
    new_booking = {
        "id": max([b["id"] for b in bookings], default=0) + 1,
        "desk_id": data.desk_id,
        "customer_name": data.customer_name,
        "booking_date": data.booking_date,
        "payment_status": data.payment_status
    }
    bookings.append(new_booking)
    return new_booking

# Xem danh sách lịch sử đặt chỗ
@app.get("/bookings")
def get_bookings():
    return bookings


# ==========================================
# 4. ĐOẠN ĐUÔI ĐỂ CHẠY SERVER
# ==========================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)