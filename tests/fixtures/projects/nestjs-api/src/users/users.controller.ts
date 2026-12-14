// NestJS controller: v1 detects the framework, but its method regex needs the
// parameter list to contain no ")" (so decorated parameters break it) and
// treats "if (...) {" as a method.
import { Body, Controller, Get, Param, Post } from '@nestjs/common';
import { UsersService } from './users.service';

@Controller('users')
export class UsersController {
  constructor(private readonly usersService: UsersService) {}

  @Get()
  findAll() {
    return this.usersService.findAll();
  }

  @Get(':id')
  findOne(@Param('id') id: string) {
    return this.usersService.findOne(id);
  }

  @Post()
  create(@Body() dto: { email: string }) {
    if (!dto.email) {
      throw new Error('email required');
    }
    return this.usersService.create(dto);
  }
}
