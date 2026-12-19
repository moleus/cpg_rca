use strict;
use warnings;
use FindBin;
use lib $FindBin::Bin;
use NamedLogs qw(count_names);
use Test::More;
sub test {
    my ($line,@counts)=@_;
    is_deeply([count_names("MailUtil","org.test.MailUtil",[$line])],\@counts,$line);
}
test('12:25:04 ERROR org.test.MailUtil name',1,1,1);
test('INFO [worker-1] org.test.MailUtil$Inner - stopped',1,1,1);
test('ERROR org.test.Different - org.test.MailUtil: raised',1,1,0);
test('ERROR org.test.MailUtil.send operation',1,1,0);
test('INFO MailUtil',1,0,0);
test('WARN a.org.test.MailUtil',1,0,0);
test('WARN org.test.MailUtilExtra',0,0,0);
test('INFO object$MailUtil added',0,0,0);
test('INFO org.test.Different received org.test.MailUtil$Inner',1,1,0);
done_testing();
