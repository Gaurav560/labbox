// Chapter 15: classes.

class BankAccount {
  #balance = 0;

  constructor(owner) {
    this.owner = owner;
  }

  get balance() {
    return this.#balance;
  }

  deposit(amount) {
    if (!(amount > 0)) {
      throw new RangeError(`deposit must be positive: ${amount}`);
    }
    this.#balance += amount;
  }

  withdraw(amount) {
    if (!(amount > 0)) {
      throw new RangeError(`withdrawal must be positive: ${amount}`);
    }
    if (amount > this.#balance) {
      throw new RangeError(`cannot withdraw ${amount} from ${this.#balance}`);
    }
    this.#balance -= amount;
  }
}

class Rect {
  constructor(width, height) {
    this.width = width;
    this.height = height;
  }

  area() {
    return this.width * this.height;
  }
}

class Circle {
  constructor(radius) {
    this.radius = radius;
  }

  area() {
    return Math.PI * this.radius ** 2;
  }
}

function totalArea(shapes) {
  let total = 0;
  for (const s of shapes) {
    total += s.area();
  }
  return Math.round(total * 100) / 100;
}

if (require.main === module) {
  const account = new BankAccount("Riya");
  account.deposit(500);
  account.withdraw(200);
  console.log(account.owner, account.balance);

  // Two amounts that the account should refuse.
  const attempt = (name, action) => {
    try {
      action();
      console.log(name, "went through");
    } catch (error) {
      console.log(name, "was refused:", error.name);
    }
  };
  attempt("deposit(-5)", () => account.deposit(-5));
  attempt("withdraw(1000)", () => account.withdraw(1000));
  console.log("balance now", account.balance);

  console.log(totalArea([new Rect(3, 4), new Circle(1)]));
}

module.exports = { BankAccount, Rect, Circle, totalArea };
