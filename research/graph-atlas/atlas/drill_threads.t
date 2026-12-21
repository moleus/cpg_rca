use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use DrillThreads qw(names groups);

my $x='10000000-0000-0000-0000-000000000001';
my $y='10000000-0000-0000-0000-000000000002';
my @lines=("[$x:foreman] INFO a","[$x:foreman] INFO a","[$x:foreman] WARN b",
    "[$x:frag:2:1] INFO c $y","[$x:frag:2:1] WARN d","[$x:frag:2:9] ERROR e",
    "[$y:frag:2:1] INFO a","INFO [$x:foreman]","[$x:foreman][$y:foreman] WARN f",
    "[00000000-0000-0000-0000-000000000000:foreman] INFO bad","[$x:frag:2] ERROR missing");
is_deeply(groups(1,1,@lines),{lines=>10, tags=>6, rejected=>2, foreman=>2,fragment=>4,
    queries=>2,repeated=>1,same_foreman=>1,same_fragment=>1,across_roles=>6,across_fragments=>2,across_queries=>5});
is(groups(0,0,@lines)->{tags},0);
is(groups(0,1,@lines)->{across_roles},0);
is(groups(1,0,@lines)->{tags},2);
my $f='t.setName(QueryIdHelper.getQueryId(queryId) + ":foreman");';
my $w='String newThreadName = String.format("%s:frag:%s:%s", QueryIdHelper.getQueryId(fragmentHandle.getQueryId()), fragmentHandle.getMajorFragmentId(), fragmentHandle.getMinorFragmentId()); t.setName(newThreadName);';
my $h='return (new UUID(queryId.getPart1(), queryId.getPart2())).toString();';
is_deeply([names($f,$w,$h)],[1,1]);
$w=~s/Major/Minor/;
is_deeply([names("// $f",$w,$h)],[0,0]);
eval { names($f,$w,'') };
like($@,qr/UUID/);
done_testing;
