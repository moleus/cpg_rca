use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
use Digest::SHA qw(sha1_hex);
use ApacheFields qw(load_json log_lines digest);

my $k='DRILL-1948';
my $r=index_by('results/path-rescue-cases.csv','issue')->{$k};
is_deeply([@$r{qw(gold best retrieved call receiver blind100)}],[1,1033,0,1,0,1]);
my $p=index_by('results/fourteenth-pairs.csv','issue')->{$k};
my $root=$ENV{FOURTEENTH_INPUTS};
SKIP: {
    skip 'needs pinned metadata, patch blobs and ticket pages', 12 unless $root;
    my @reports=grep {$_->{key} eq $k} map {@{load_json($_)->{issues}}} sort glob "$root/jira/DRILL/*.json";
    is(scalar @reports,1);
    my $fields=$reports[0]{fields};
    is(digest($fields),$p->{fields_sha256});
    is(scalar log_lines($fields->{description}),5);
    my @frames=($fields->{description}=~/\bat ([\w.\$]+)\([^()\r\n]*\.java:\d+\)/gu);
    ok(grep {/FragmentExecutor\.internalFail$/} @frames);
    ok(!grep {/ColumnChunkIncPageReader|CompatibilityUtil/} @frames);
    $ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
    sub git_bytes {
        my ($d,@args)=@_;
        open my $h,'-|','git','-C',"$d/drill.git",@args or die $!;
        local $/;
        my $data=<$h>;
        close $h or die "git @args";
        return $data;
    }
    my $file='exec/java-exec/src/main/java/parquet/hadoop/ColumnChunkIncReadStore.java';
    my $from=git_bytes($root,'cat-file','blob',"$p->{parent}:$file");
    my $to=git_bytes($root,'cat-file','blob',"$p->{fix}:$file");
    is(sha1_hex("blob ".length($from)."\0".$from),'2a3124c9ccbdbec096aa3242140081bae2289f29');
    is(sha1_hex("blob ".length($to)."\0".$to),'f2fe3762c62fbc9a1e2c52b2a315c33664ff7146');
    my $paths=git_bytes($root,'ls-tree','-r','--name-only','-z',$p->{parent});
    ok(!grep {/(?:^|\/)CompatibilityUtil\.java$/} split /\0/,$paths);
    like($from,qr/import parquet\.hadoop\.util\.CompatibilityUtil;/);
    like($from,qr/ByteBuffer buffer = buf\.nioBuffer\(0, pageHeader\.compressed_page_size\);\s*CompatibilityUtil\.getBuf\(in, buffer, pageHeader\.compressed_page_size\);\s*return new Page\(\s*decompressor\.decompress\(BytesInput\.from\(buffer, 0, pageHeader\.compressed_page_size\)/);
    is(($from=~s/^([ ]+)(CompatibilityUtil\.getBuf\(in, buffer, pageHeader\.compressed_page_size\);)$/$1while (buffer.remaining() > 0) {\n$1  $2\n$1}/mg),1);
    is(0+($from eq $to),1);
}
done_testing();
