use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Digest::SHA qw(sha1_hex sha256_hex);
use XML::LibXML;
use IPC::Open2;
use Encode qw(encode_utf8);

my $wsdl='http://schemas.xmlsoap.org/wsdl/';
my $v2='http://www.w3.org/ns/wsdl';
sub declarations {
    my ($xml)=@_;
    return if $xml=~/<!DOCTYPE\b/ || index($xml,"\0")>=0;
    my $parser=XML::LibXML->new(no_network=>1,load_ext_dtd=>0,expand_entities=>0,recover=>0);
    my $doc=eval {$parser->load_xml(string=>$xml)};
    return unless $doc && !$doc->internalSubset;
    my $q=XML::LibXML::XPathContext->new($doc);
    $q->registerNs('w',$wsdl);
    $q->registerNs('v',$v2);
    my @names=map {$_->value} $q->findnodes('/w:definitions/w:portType/w:operation/@name | /v:description/v:interface/v:operation/@name');
    return \@names;
}

sub scan {
    my ($w,$network)=@_;
    die 'archive root and optional --fetch' unless $w && (!$network || $network eq '--fetch');
    local $ENV{GIT_NO_LAZY_FETCH}=1;
    local $ENV{GIT_NO_REPLACE_OBJECTS}=1;
    my $inventory=index_by('results/service-contracts.csv',qw(wave issue));
    print "wave,issue,files,unique,rejected,declarations,operations,manifest,hashes\n";
    for my $file (sort glob 'whole/results/operations46/*-receipts.csv') {
        my ($wave)=$file=~m{/([a-z]+)-receipts\.csv$};
        my $pins=index_by("results/$wave-pairs.csv",'issue');
        for my $r (rows($file)) {
            my $k=$r->{issue};
            my $p=delete $inventory->{"$wave/$k"} or die $k;
            next unless $r->{operation_n} && $p->{wsdl};
            my ($repo,$parent)=@$p{qw(repo parent)};
            die $k unless $repo=~/^[\w.-]+$/ && $parent=~/^[a-f0-9]{40}$/ &&
                $repo eq $pins->{$k}{repo} && $parent eq $pins->{$k}{parent};
            my $d="$w/$wave/$repo.git";
            my @git=('git','-C',$d,'-c','pack.threads=1','-c','gc.auto=0','-c','maintenance.auto=false');
            open my $h,'-|',@git,'ls-tree','-rz','--full-tree',$parent or die $!;
            my (%paths,%blobs);
            {
                local $/="\0";
                while (<$h>) {
                    chomp;
                    next unless /^100(?:644|755) blob ([a-f0-9]{40})\t(.*\.wsdl)\z/is;
                    $paths{$2}=$1;
                    ++$blobs{$1};
                }
            }
            close $h or die $!;
            die $k unless keys(%paths)==$p->{wsdl};
            my $sig=sha256_hex(join '',map {"$paths{$_}  $_\n"} sort keys %paths);
            my $check=open2(my $info,my $query,@git,'cat-file','--batch-check');
            my @miss;
            for my $id(sort keys %blobs) {
                print $query "$id\n";
                my $line=<$info>;
                if ($line eq "$id missing\n") { push @miss,$id }
                else { die $line unless $line=~/^$id blob \d+\n$/ }
            }
            close $query or die $!;
            close $info or die $!;
            waitpid($check,0)==$check && !$? or die 'object inventory';
            if (@miss) {
                die "$k missing ".scalar(@miss) unless $network;
                my $url="https://github.com/apache/$repo.git";
                open my $get,'|-',@git,'-c','url.https://github.com/apache/.insteadOf=https://github.com/apache/',
                    '-c','fetch.negotiationAlgorithm=noop','-c','http.version=HTTP/1.1',
                    'fetch','--no-tags','--no-write-fetch-head','--no-auto-maintenance','--no-filter',
                    '--quiet','--stdin',$url or die $!;
                print $get "$_\n" for @miss;
                close $get or die "$k fetch";
            }
            my ($bad,$count,%ops)=(0,0);
            my $pid=open2(my $out,my $in,@git,'cat-file','--batch');
            for my $id(sort keys %blobs) {
                print $in "$id\n";
                my $line=<$out>;
                die "$k $id" unless $line=~/^$id blob (\d+)\n$/;
                my ($size,$raw)=($1,'');
                while (length $raw<$size) {
                    read($out,$raw,$size-length($raw),length($raw)) or die $id;
                }
                die $id unless <$out> eq "\n" && sha1_hex("blob $size\0".$raw) eq $id;
                my $names=declarations($raw);
                if (!$names) {++$bad;next}
                $count+=@$names;
                $ops{sha256_hex(encode_utf8($_))}=1 for @$names;
            }
            close $in or die $!;
            close $out or die $!;
            waitpid($pid,0)==$pid && !$? or die 'object stream';
            print join(',',$wave,$k,scalar keys %paths,scalar keys %blobs,$bad,$count,
                       scalar keys %ops,$sig,join(' ',sort keys %ops)),"\n";
        }
    }
}
scan(@ARGV) unless caller;
1;
